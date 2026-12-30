module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, 25, ...

    reg         rst;
    reg  [5:0]  stall;
    reg         flush;
    reg  [31:0] new_pc;
    reg         branch_flag_i;
    reg  [31:0] branch_target_address_i;
    wire [31:0] r_pc, d_pc;
    wire        r_ce, d_ce;

    RefModule good1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(r_pc), .ce(r_ce));
    TopModule top_module1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(d_pc), .ce(d_ce));

    integer errors  = 0;
    integer samples = 0;
    integer edges   = 0;
    always @(posedge clk) edges <= edges + 1;
    // pc in the single cycle after the first edge that samples rst=1 (ce still 1 before that edge) is not compared: the prompt only says
    // that pc is cleared when ce==0, so a design that also clears pc directly on rst at that edge is accepted.
    reg mask_pc = 1'b0;
    always @(posedge clk) mask_pc <= (rst === 1'b1) && (r_ce === 1'b1);

    // ce is defined after the first edge (rst held high at edge 1); pc after the second edge (ce==0 clears it).
    task automatic check;
        reg bad;
        begin
            if (edges >= 1) begin
                samples = samples + 1;
                bad = (r_ce !== d_ce);
                if (edges >= 2 && !mask_pc && (r_pc !== d_pc)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t edges=%0d rst=%b stall=%b flush=%b new_pc=%h br=%b tgt=%h : ref pc=%h ce=%b dut pc=%h ce=%b",
                                 $time, edges, rst, stall, flush, new_pc, branch_flag_i, branch_target_address_i,
                                 r_pc, r_ce, d_pc, d_ce);
                end
            end
        end
    endtask

    // called at P+3: apply new inputs, sample B at P+8, sample A at next P+2, return at next P+3
    task automatic cyc(input r, input [5:0] s, input f, input [31:0] np, input b, input [31:0] bt);
        begin
            rst = r; stall = s; flush = f; new_pc = np; branch_flag_i = b; branch_target_address_i = bt;
            #5 check;
            @(posedge clk);
            #2 check;
            #1;
        end
    endtask

    function automatic [31:0] pick32(input integer dummy);
        reg [31:0] r;
        begin
            r = $urandom;
            case ($urandom % 12)
                0: pick32 = 32'h0;
                1: pick32 = 32'hFFFFFFFC;
                2: pick32 = 32'hFFFFFFFF;
                3: pick32 = 32'h7FFFFFFC;
                4: pick32 = 32'h80000000;
                5: pick32 = 32'hFFFFFFF8;
                default: pick32 = r;
            endcase
        end
    endfunction

    integer i, n, rl;
    integer p_rst, p_stall0, p_flush, p_br;
    reg [5:0] sv;

    task automatic run_random(input integer cycles, input integer prst, input integer pst0, input integer pfl, input integer pbr);
        integer c;
        integer rlen;
        reg r_cur;
        begin
            rlen = 0;
            for (c = 0; c < cycles; c = c + 1) begin
                if (rlen > 0) begin rlen = rlen - 1; r_cur = 1'b1; end
                else if (($urandom % 1000) < prst) begin rlen = $urandom % 3; r_cur = 1'b1; end
                else r_cur = 1'b0;
                sv = $urandom;
                sv[0] = (($urandom % 100) < pst0);
                cyc(r_cur, sv, (($urandom % 100) < pfl), pick32(0), (($urandom % 100) < pbr), pick32(0));
            end
        end
    endtask

    initial begin
        rst = 1'b1; stall = 6'b0; flush = 1'b0; new_pc = 32'h0; branch_flag_i = 1'b0; branch_target_address_i = 32'h0;
        @(posedge clk);
        #2 check;
        #1;
        // ---- initial reset: held for several edges; flush/branch/stall activity while ce==0 must not matter
        cyc(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b1, 6'b111111, 1'b1, 32'h1234_5678, 1'b1, 32'h8765_4320);
        cyc(1'b1, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000_0100);
        // ---- release: the first edge with rst=0 still sees ce==0 (pc cleared), then ce=1 and pc starts at 4
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        for (i = 0; i < 12; i = i + 1) cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- only stall[0] matters
        cyc(1'b0, 6'b111110, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b111110, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b111111, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b101010, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b010101, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- branch taken / not taken while stalled
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000_0400);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0000_0800);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b1, 32'h0000_0C00);   // stalled: branch not taken, pc holds
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b1, 32'h0000_0C00);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000_0C00);   // now taken
        cyc(1'b0, 6'b100000, 1'b0, 32'h0, 1'b1, 32'h0000_1000);   // stall[5] only: still taken
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- flush: new_pc wins, also over stall[0] and over branch
        cyc(1'b0, 6'b000000, 1'b1, 32'h0000_2000, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b1, 32'h0000_3000, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b1, 32'h0000_4000, 1'b1, 32'h0000_5000);
        cyc(1'b0, 6'b000000, 1'b1, 32'h0000_6000, 1'b1, 32'h0000_7000);
        cyc(1'b0, 6'b111111, 1'b1, 32'h0000_6004, 1'b1, 32'h0000_7000);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- wrap-around
        cyc(1'b0, 6'b000000, 1'b1, 32'hFFFF_FFF8, 1'b0, 32'h0);
        for (i = 0; i < 5; i = i + 1) cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'hFFFF_FFFF);
        for (i = 0; i < 3; i = i + 1) cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- mid-run reset of 1, 2, 3 cycles (pc keeps its normal update at the rst edge, ce falls, pc cleared one edge later)
        for (n = 1; n <= 3; n = n + 1) begin
            cyc(1'b0, 6'b000000, 1'b1, 32'h0000_AA00 + n * 16, 1'b0, 32'h0);
            for (i = 0; i < 3; i = i + 1) cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
            for (rl = 0; rl < n; rl = rl + 1)
                cyc(1'b1, 6'b000000, (rl == 1), 32'h0000_BB00, (rl == 2), 32'h0000_CC00);   // flush/branch while resetting
            for (i = 0; i < 4; i = i + 1) cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        end
        // reset while stalled / during flush / branch
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b1, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1'b1, 6'b000000, 1'b1, 32'h0000_DD00, 1'b0, 32'h0);
        cyc(1'b0, 6'b000000, 1'b1, 32'h0000_DD04, 1'b0, 32'h0);   // ce still 0 at this edge: pc cleared, flush ignored
        cyc(1'b0, 6'b000000, 1'b1, 32'h0000_DD08, 1'b0, 32'h0);   // ce back to 1: flush takes effect
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        // ---- random phases with different mixes
        run_random(4000, 0,   20, 5,  10);   // no reset, light stall, rare flush
        run_random(4000, 0,   60, 20, 30);   // heavy stall, frequent flush/branch
        run_random(4000, 0,   0,  0,  50);   // never stalled, many branches
        run_random(4000, 0,   30, 40, 40);
        run_random(6000, 30,  30, 10, 25);   // with random resets
        run_random(3000, 120, 50, 15, 25);   // frequent short resets
        run_random(2000, 0,   10, 0,  0);    // plain counting with some stalls
        cyc(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        #1 $finish;
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
