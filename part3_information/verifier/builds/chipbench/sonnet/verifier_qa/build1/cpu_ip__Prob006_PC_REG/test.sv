// Testbench: PC register: reset only at start-up; priority ce==0 > flush > stall[0] > branch > +4
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst;
    reg  [5:0] stall;
    reg  flush;
    reg  [31:0] new_pc;
    reg  branch_flag_i;
    reg  [31:0] branch_target_address_i;
    wire [31:0] pc_r;
    wire [31:0] pc_d;
    wire ce_r;
    wire ce_d;

    RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_r), .ce(ce_r));
    TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_d), .ce(ce_d));

    localparam W = 33;
    wire [W-1:0] rv = {pc_r, ce_r};
    wire [W-1:0] dv = {pc_d, ce_d};
    wire [W-1:0] cv = {{32{1'b1}}, {1{1'b1}}};

    integer errors  = 0;
    integer samples = 0;

    // bit compared when care=1 and the reference bit is not X (X in the reference matches anything); Z must match Z
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(rv, dv, cv)) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ref=%h dut=%h care=%h rst=%b stall=%b flush=%b new_pc=%h br=%b tgt=%h", $time, rv, dv, cv, rst, stall, flush, new_pc, branch_flag_i, branch_target_address_i);
            end
        end
    endtask

    // sampling: posedge-10, posedge+20, negedge+20 (posedge at 50+100k)
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // synchronous inputs change 10 after posedge
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask


    function automatic [31:0] rnd_addr;
        input integer dummy;
        begin
            case ($urandom % 8)
                0: rnd_addr = {$urandom} & 32'h0000_00FC;
                1: rnd_addr = 32'hFFFF_FFF8 + (($urandom % 4) * 4);
                2: rnd_addr = {$urandom} & 32'h0000_FFFC;
                default: rnd_addr = {$urandom} & 32'hFFFF_FFFC;
            endcase
        end
    endfunction

    initial begin

        integer ph, n, pf, pb, ps;
        // reset only at start-up: 3 edges in reset, all other inputs low
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        tick; tick; tick;
        rst = 0;           // released between edge 3 and edge 4
        tick;              // edge 4 (ce still 0): flush/branch/stall stay low
        // plain counting for a while (pc+4, wrap-free)
        repeat (12) tick;
        // directed priority cases
        tick; flush = 1; new_pc = 32'h0000_1000;                         // flush
        tick; flush = 0; stall = 6'b000001;                              // stall holds
        tick; branch_flag_i = 1; branch_target_address_i = 32'h0000_2000; // branch while stalled -> not taken
        tick; stall = 6'b000001; flush = 1; new_pc = 32'h0000_3000;       // flush wins over stall and branch
        tick; flush = 0; branch_flag_i = 0; stall = 6'b000000;
        tick; branch_flag_i = 1; branch_target_address_i = 32'h0000_4000; // taken branch
        tick; flush = 1; new_pc = 32'h0000_5000;                          // flush wins over branch
        tick; flush = 0; branch_flag_i = 0;
        tick; stall = 6'b111110;                                          // other stall bits alone do not hold
        tick; stall = 6'b111111;
        tick; stall = 6'b000000;
        tick; flush = 1; new_pc = 32'hFFFF_FFF8; flush = 1;
        tick; flush = 0; stall = 0;
        repeat (4) tick;                                                  // 32-bit wrap
        // random phases with different event densities
        for (ph = 0; ph < 120; ph = ph + 1) begin
            case (ph % 4)
                0: begin pf = 2;  pb = 5;  ps = 5;  end    // sparse
                1: begin pf = 15; pb = 30; ps = 30; end    // normal
                2: begin pf = 40; pb = 50; ps = 50; end    // dense
                3: begin pf = 0;  pb = 0;  ps = 0;  end    // pure counting
            endcase
            for (n = 0; n < 50; n = n + 1) begin
                tick;
                flush = ($urandom % 100) < pf;
                branch_flag_i = ($urandom % 100) < pb;
                stall = $urandom;
                stall[0] = ($urandom % 100) < ps;
                if (ph % 4 == 3) stall = 0;
                new_pc = rnd_addr(0);
                branch_target_address_i = rnd_addr(0);
            end
        end

        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
