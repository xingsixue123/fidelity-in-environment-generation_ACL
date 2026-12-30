`timescale 1ns/1ps
// PC register. All inputs are driven 1ns after posedge; in ~half of the cycles the inputs first carry random "decoy"
// values (including rst/flush/stall/branch) that are replaced 5ns later (1ns after negedge) by the real values; only the real
// values are present at the next posedge. Designs that react to rst/inputs asynchronously, on the negedge or combinationally fail.
// Outputs: ce compared from the first posedge on, pc from the second posedge on (reset is held >= 4 edges at start).
// Compared 1ns after each input change and at posedge+4 / posedge+9.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg         rst;
    reg  [5:0]  stall;
    reg         flush;
    reg  [31:0] new_pc;
    reg         branch_flag_i;
    reg  [31:0] branch_target_address_i;
    wire [31:0] pc_ref, pc_dut;
    wire        ce_ref, ce_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i),
                     .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

    integer nedge = 0;
    always @(posedge clk) nedge = nedge + 1;

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            if (nedge >= 1) begin
                samples = samples + 1;
                if (ce_ref !== ce_dut || (nedge >= 2 && pc_ref !== pc_dut)) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d edge=%0d ref pc=%h ce=%b dut pc=%h ce=%b (rst=%b stall=%b flush=%b bf=%b)",
                        $time, tag, nedge, pc_ref, ce_ref, pc_dut, ce_dut, rst, stall, flush, branch_flag_i);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    // one clock cycle; the values (r, st, fl, np, bf, bt) are those present at the NEXT posedge
    task automatic cyc(input r, input [5:0] st, input fl, input [31:0] np, input bf, input [31:0] bt);
        begin
            @(posedge clk);
            #1;
            if ($urandom % 2) begin   // decoy values for the first 5 ns
                rst = ($urandom % 3 == 0); stall = $urandom; flush = $urandom; new_pc = $urandom;
                branch_flag_i = $urandom; branch_target_address_i = $urandom;
            end else begin
                rst = r; stall = st; flush = fl; new_pc = np; branch_flag_i = bf; branch_target_address_i = bt;
            end
            #1 check(3);
            #4;
            rst = r; stall = st; flush = fl; new_pc = np; branch_flag_i = bf; branch_target_address_i = bt;
            #1 check(4);
        end
    endtask

    task automatic run(input integer n, input r, input [5:0] st, input fl, input [31:0] np, input bf, input [31:0] bt);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) cyc(r, st, fl, np, bf, bt);
        end
    endtask

    function automatic [31:0] pcval(input integer kind);
        reg [31:0] v;
        begin
            v = $urandom;
            case (kind % 10)
                0: pcval = 32'hFFFF_FFFC;
                1: pcval = 32'hFFFF_FFFF;
                2: pcval = 32'hFFFF_FFF8;
                3: pcval = 32'h0000_0000;
                4: pcval = 32'h7FFF_FFFC;
                5: pcval = {v[31:2], 2'b00};
                6: pcval = {24'd0, v[7:0]};
                7: pcval = 32'h8000_0000 | v[15:0];
                default: pcval = v;
            endcase
        end
    endfunction

    integer i, mode, pr_st, pr_fl, pr_br, pr_rst;
    reg r_; reg [5:0] st_; reg fl_, bf_;
    reg [31:0] np_, bt_;

    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;

        // ---- initial reset: held for >= 4 edges, with flush/branch/stall active in some cycles (ce==0 must win)
        cyc(1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(1, 6'b000000, 1'b1, 32'h1234_5670, 1'b0, 32'h0);
        cyc(1, 6'b000001, 1'b1, 32'h1234_5670, 1'b1, 32'h0000_0F00);
        cyc(1, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000_0F00);
        cyc(1, 6'b111110, 1'b1, 32'hFFFF_FFF0, 1'b1, 32'h0000_0F00);
        // release: ce goes 1 one edge later, pc cleared at that edge, then counts +4
        run(12, 0, 6'b000000, 0, 32'h0, 0, 32'h0);

        // ---- stall[0] holds, other stall bits irrelevant
        run(5, 0, 6'b000001, 0, 32'h0, 0, 32'h0);
        run(3, 0, 6'b111111, 0, 32'h0, 0, 32'h0);
        run(4, 0, 6'b111110, 0, 32'h0, 0, 32'h0);
        run(4, 0, 6'b011110, 0, 32'h0, 0, 32'h0);
        run(4, 0, 6'b100000, 0, 32'h0, 0, 32'h0);
        // ---- stall with branch: branch not taken
        run(3, 0, 6'b000001, 0, 32'h0, 1, 32'h0000_0400);
        run(2, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        // ---- branch taken, then continue +4 from target (also unaligned targets)
        run(1, 0, 6'b000000, 0, 32'h0, 1, 32'h0000_0400);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000010, 0, 32'h0, 1, 32'h0000_0A03);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(3, 0, 6'b000000, 0, 32'h0, 1, 32'h0000_0A03);          // repeated branch
        // ---- flush: updates to new_pc even with stall[0]=1, and wins over branch
        run(1, 0, 6'b000000, 1, 32'h0000_2000, 0, 32'h0);
        run(3, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000001, 1, 32'h0000_3000, 0, 32'h0);
        run(3, 0, 6'b000001, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000001, 1, 32'h0000_4000, 1, 32'h0000_5000);
        run(2, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000000, 1, 32'h0000_6000, 1, 32'h0000_7000);
        run(2, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(3, 0, 6'b000001, 1, 32'h0000_8000, 0, 32'h0);          // consecutive flushes under stall
        run(2, 0, 6'b000000, 1, 32'h0000_9000, 0, 32'h0);          // flush for 2 cycles in a row
        // ---- wrap-around
        run(1, 0, 6'b000000, 1, 32'hFFFF_FFF8, 0, 32'h0);
        run(5, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000000, 0, 32'h0, 1, 32'hFFFF_FFFF);
        run(2, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 0, 6'b000000, 1, 32'h7FFF_FFFC, 0, 32'h0);
        run(3, 0, 6'b000000, 0, 32'h0, 0, 32'h0);

        // ---- mid-run reset of various lengths (pc must still advance on the edge where rst is first seen, cleared next edge)
        run(1, 1, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(2, 1, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 1, 6'b000001, 0, 32'h0, 0, 32'h0);                  // reset together with stall
        run(3, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 1, 6'b000000, 1, 32'h0000_AAA0, 0, 32'h0);          // reset together with flush: pc<=new_pc on that edge, 0 on next
        run(1, 0, 6'b000000, 1, 32'h0000_BBB0, 0, 32'h0);          // flush while ce==0 (pc must be 0)
        run(3, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        run(1, 1, 6'b000000, 0, 32'h0, 1, 32'h0000_CC00);          // reset together with branch
        run(1, 0, 6'b000000, 0, 32'h0, 1, 32'h0000_CC00);          // branch while ce==0 (pc must be 0)
        run(3, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        // reset / release / reset alternating every cycle
        for (i = 0; i < 12; i = i + 1) cyc(i[0], 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        for (i = 0; i < 12; i = i + 1) cyc(i[1], 6'b000000, i[0], 32'h0000_0100 + i, i[2], 32'h0000_0200 + i);
        run(4, 0, 6'b000000, 0, 32'h0, 0, 32'h0);

        // ---- constrained-random in several modes
        for (i = 0; i < 24000; i = i + 1) begin
            if (i % 300 == 0) begin
                mode = $urandom % 5;
                case (mode)
                    0: begin pr_st = 4;  pr_fl = 8;  pr_br = 4;  pr_rst = 60; end
                    1: begin pr_st = 16; pr_fl = 40; pr_br = 16; pr_rst = 150; end
                    2: begin pr_st = 2;  pr_fl = 4;  pr_br = 2;  pr_rst = 40; end
                    3: begin pr_st = 3;  pr_fl = 6;  pr_br = 3;  pr_rst = 4; end
                    default: begin pr_st = 1000000; pr_fl = 1000000; pr_br = 1000000; pr_rst = 100000; end
                endcase
            end
            r_  = ($urandom % pr_rst == 0);
            st_ = $urandom; st_[0] = ($urandom % pr_st == 0);
            fl_ = ($urandom % pr_fl == 0);
            bf_ = ($urandom % pr_br == 0);
            np_ = pcval($urandom);
            bt_ = pcval($urandom);
            // sometimes keep a reset for several cycles
            if (r_ && ($urandom % 3 == 0)) begin
                run(1 + $urandom % 4, 1, st_, fl_, np_, bf_, bt_);
            end else cyc(r_, st_, fl_, np_, bf_, bt_);
        end
        run(6, 0, 6'b000000, 0, 32'h0, 0, 32'h0);
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
