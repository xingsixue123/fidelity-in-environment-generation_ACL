// Testbench: chapter12 pipeline controller (combinational); new_pc is don't-care while a stall request is served without exception
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst;
    reg  [31:0] excepttype_i;
    reg  [31:0] cp0_epc_i;
    reg  stallreq_from_if;
    reg  stallreq_from_id;
    reg  stallreq_from_ex;
    reg  stallreq_from_mem;
    wire [31:0] new_pc_r;
    wire [31:0] new_pc_d;
    wire flush_r;
    wire flush_d;
    wire [5:0] stall_r;
    wire [5:0] stall_d;

    RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_r), .flush(flush_r), .stall(stall_r));
    TopModule dut_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_d), .flush(flush_d), .stall(stall_d));

    localparam W = 39;
    wire [W-1:0] rv = {new_pc_r, flush_r, stall_r};
    wire [W-1:0] dv = {new_pc_d, flush_d, stall_d};
    wire [W-1:0] cv = {{32{(!(!rst && excepttype_i == 32'h0 && (stallreq_from_if | stallreq_from_id | stallreq_from_ex | stallreq_from_mem)))}}, {1{1'b1}}, {6{1'b1}}};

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
                    $display("MISMATCH t=%0t ref=%h dut=%h care=%h rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b", $time, rv, dv, cv, rst, excepttype_i, cp0_epc_i, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem);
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


    function automatic [31:0] pickexc;
        input integer dummy;
        begin
            case ($urandom % 9)
                0, 1, 2: pickexc = 32'h0;
                3: pickexc = 32'h00000001;
                4: pickexc = 32'h00000008;
                5: pickexc = 32'h0000000a;
                6: pickexc = 32'h0000000d;
                7: pickexc = 32'h0000000c;
                default: pickexc = 32'h0000000e;
            endcase
        end
    endfunction

    initial begin

        integer i, j, r;
        reg [31:0] ex [0:6];
        ex[0] = 32'h0; ex[1] = 32'h1; ex[2] = 32'h8; ex[3] = 32'ha; ex[4] = 32'hd; ex[5] = 32'hc; ex[6] = 32'he;
        rst = 0; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0000;
        // exhaustive: reset x exception x 16 stall-request combinations (new epc each time)
        for (r = 0; r < 2; r = r + 1)
            for (i = 0; i < 7; i = i + 1)
                for (j = 0; j < 16; j = j + 1) begin
                    tick;
                    rst = r[0]; excepttype_i = ex[i]; cp0_epc_i = $urandom;
                    {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = j[3:0];
                end
        // epc corner values with ERET
        for (i = 0; i < 4; i = i + 1) begin
            tick; rst = 0; excepttype_i = 32'he; cp0_epc_i = (i == 0) ? 32'h0 : (i == 1) ? 32'hFFFFFFFF : (i == 2) ? 32'h80000000 : 32'h00000001;
        end
        // random
        repeat (4000) begin
            tick;
            rst = ($urandom % 10 == 0);
            excepttype_i = pickexc(0);
            cp0_epc_i = $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = $urandom;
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
