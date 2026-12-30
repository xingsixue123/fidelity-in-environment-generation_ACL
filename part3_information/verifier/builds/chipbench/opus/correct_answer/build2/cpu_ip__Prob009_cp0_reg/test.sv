`timescale 1 ps/1 ps

// Clock: posedge at 5,15,...; inputs change right after negedges; outputs compared 1 ps before every edge.
// Checked: all register outputs cycle-exactly (registered, updated at posedge), data_o combinationally for
// raddr in {9,11,12,13,14,15,16} and whenever rst is high (must be 0).
// Not driven / masked (unspecified by the prompt):
//  - data_o for other read addresses (masked);
//  - writes to PrId(15)/Config(16) (never issued); other unlisted write addresses are issued (no effect);
//  - the exact set of writable Cause bits: Cause writes carry the current cause value except bits [9:8]
//    (IP[1:0], software interrupts), int_i equals the current IP field in that cycle and no exception occurs;
//  - we_i together with an exception that changes registers (1,8,a,c,d,e) in the same cycle (priority open);
//  - a Compare write at an edge where count_o == compare_o != 0 (timer set vs clear priority open).
// Reset type not stated: registers compared from the first posedge inside reset.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, we_i, is_in_delayslot_i;
    logic [4:0]  waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i, current_inst_addr_i;
    logic [5:0]  int_i;

    wire [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    wire [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    wire        timer_int_o_ref, timer_int_o_dut;

    RefModule good1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref),
        .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut),
        .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut));

    int errors = 0, samples = 0, errortime = 0;
    int ec[9], et[9];
    bit reg_en = 0;     // register outputs compared

    wire rd_listed = (raddr_i == 5'd9) || (raddr_i == 5'd11) || (raddr_i == 5'd12) || (raddr_i == 5'd13) ||
                     (raddr_i == 5'd14) || (raddr_i == 5'd15) || (raddr_i == 5'd16);

    task automatic one(input int idx, input bit bad, inout bit any);
        if (bad) begin
            if (ec[idx] == 0) et[idx] = $time;
            ec[idx]++;
            any = 1;
        end
    endtask

    task automatic check();
        bit any;
        any = 0;
        samples++;
        if (rst === 1'b1 || rd_listed) one(0, data_o_ref !== data_o_dut, any);
        if (reg_en) begin
            one(1, count_o_ref !== count_o_dut, any);
            one(2, compare_o_ref !== compare_o_dut, any);
            one(3, status_o_ref !== status_o_dut, any);
            one(4, cause_o_ref !== cause_o_dut, any);
            one(5, epc_o_ref !== epc_o_dut, any);
            one(6, config_o_ref !== config_o_dut, any);
            one(7, prid_o_ref !== prid_o_dut, any);
            one(8, timer_int_o_ref !== timer_int_o_dut, any);
        end
        if (any) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    function automatic [31:0] exc_code();
        case ($urandom_range(0, 15))
            0, 1:  exc_code = 32'h1;
            2:     exc_code = 32'h8;
            3:     exc_code = 32'ha;
            4:     exc_code = 32'hc;
            5:     exc_code = 32'hd;
            6, 7:  exc_code = 32'he;
            8:     exc_code = 32'h2;
            9:     exc_code = 32'h9;
            10:    exc_code = 32'h100 << $urandom_range(0, 8);
            11:    exc_code = 32'hf;
            default: exc_code = 32'h0;
        endcase
    endfunction

    function automatic bit effectful(input [31:0] e);
        effectful = (e == 32'h1) || (e == 32'h8) || (e == 32'ha) || (e == 32'hc) || (e == 32'hd) || (e == 32'he);
    endfunction

    // one cycle of random stimulus; p_we / p_exc in percent
    task automatic cyc(input int p_we, input int p_exc);
        int sel;
        @(negedge clk);
        raddr_i = ($urandom_range(0, 3) == 0) ? $urandom : (5'd9 + $urandom_range(0, 7));
        if (raddr_i == 5'd10) raddr_i = 5'd13;
        current_inst_addr_i = $urandom;
        is_in_delayslot_i = $urandom;
        int_i = ($urandom_range(0, 3) == 0) ? $urandom : int_i;
        excepttype_i = ($urandom_range(0, 99) < p_exc) ? exc_code() : 32'h0;
        we_i = !effectful(excepttype_i) && ($urandom_range(0, 99) < p_we);
        data_i = $urandom;
        sel = $urandom_range(0, 11);
        case (sel)
            0, 1: waddr_i = 5'd9;
            2, 3, 4: waddr_i = 5'd11;
            5, 6: waddr_i = 5'd12;
            7, 8: waddr_i = 5'd13;
            9, 10: waddr_i = 5'd14;
            default: begin
                waddr_i = $urandom;
                while (waddr_i == 5'd15 || waddr_i == 5'd16 || waddr_i == 5'd9 || waddr_i == 5'd11 ||
                       waddr_i == 5'd12 || waddr_i == 5'd13 || waddr_i == 5'd14) waddr_i = $urandom;
            end
        endcase
        if (we_i && waddr_i == 5'd9 && $urandom_range(0, 1)) data_i = compare_o_ref - $urandom_range(0, 6);
        if (we_i && waddr_i == 5'd9 && $urandom_range(0, 7) == 0) data_i = 32'hFFFF_FFFF - $urandom_range(0, 3);
        if (we_i && waddr_i == 5'd11) begin
            data_i = ($urandom_range(0, 7) == 0) ? 32'd0 : count_o_ref + $urandom_range(1, 12);
            if (compare_o_ref != 32'd0 && count_o_ref == compare_o_ref) we_i = 0;
        end
        if (we_i && waddr_i == 5'd12 && $urandom_range(0, 1)) data_i[1] = $urandom_range(0, 1);
        if (we_i && waddr_i == 5'd13) begin
            data_i = cause_o_ref;
            data_i[9:8] = $urandom;
            int_i = cause_o_ref[15:10];
        end
    endtask

    task automatic do_reset(input int n);
        @(negedge clk);
        reg_en = 0; rst = 1; we_i = 0; excepttype_i = 0;
        @(posedge clk); #1 reg_en = 1;
        repeat (n) @(negedge clk);
        rst = 0;
    endtask

    int i;
    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 5'd15; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 32'h100; is_in_delayslot_i = 0;
        @(posedge clk); #1 reg_en = 1;
        @(negedge clk); raddr_i = 5'd16;
        @(negedge clk); raddr_i = 5'd12;
        rst = 0;
        // directed: reads of every register after reset, timer interrupt, exceptions with EXL 0/1, ERET
        for (i = 9; i <= 16; i++) begin @(negedge clk); raddr_i = i; end
        @(negedge clk); we_i = 1; waddr_i = 5'd11; data_i = count_o_ref + 5; raddr_i = 5'd11;
        @(negedge clk); we_i = 0; raddr_i = 5'd9;
        repeat (8) @(negedge clk);
        @(negedge clk); we_i = 1; waddr_i = 5'd11; data_i = count_o_ref + 3;  // clears timer_int_o
        @(negedge clk); we_i = 0;
        repeat (6) @(negedge clk);
        @(negedge clk); excepttype_i = 32'h8; current_inst_addr_i = 32'h0000_1000; is_in_delayslot_i = 0; raddr_i = 5'd14;
        @(negedge clk); excepttype_i = 32'ha; current_inst_addr_i = 32'h0000_2000; is_in_delayslot_i = 1; raddr_i = 5'd13;
        @(negedge clk); excepttype_i = 32'h1; current_inst_addr_i = 32'h0000_3000; is_in_delayslot_i = 1; raddr_i = 5'd14;
        @(negedge clk); excepttype_i = 32'he; raddr_i = 5'd12;
        @(negedge clk); excepttype_i = 32'hd; current_inst_addr_i = 32'h0000_4000; is_in_delayslot_i = 1;
        @(negedge clk); excepttype_i = 32'h0; int_i = 6'b101101; raddr_i = 5'd13;
        @(negedge clk); excepttype_i = 32'he;
        @(negedge clk); excepttype_i = 32'hc; current_inst_addr_i = 32'h0000_5004; is_in_delayslot_i = 0;
        @(negedge clk); excepttype_i = 32'h0; we_i = 1; waddr_i = 5'd14; data_i = 32'hCAFE_0000; raddr_i = 5'd14;
        @(negedge clk); we_i = 1; waddr_i = 5'd12; data_i = 32'h1000_0001;
        @(negedge clk); we_i = 1; waddr_i = 5'd9; data_i = 32'hFFFF_FFFE; raddr_i = 5'd9;
        @(negedge clk); we_i = 0;
        repeat (4) @(negedge clk);
        // random traffic with different densities
        repeat (600) cyc(30, 30);
        repeat (300) cyc(70, 10);
        repeat (300) cyc(10, 70);
        do_reset(2);
        repeat (400) cyc(40, 40);
        // reset while registers hold non-reset values, then more traffic
        do_reset(3);
        repeat (600) cyc(25, 50);
        @(negedge clk); we_i = 0; excepttype_i = 0;
        repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (ec[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", ec[0], et[0]);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (ec[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", ec[1], et[1]);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (ec[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", ec[2], et[2]);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (ec[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", ec[3], et[3]);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (ec[4]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", ec[4], et[4]);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (ec[5]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", ec[5], et[5]);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (ec[6]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", ec[6], et[6]);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (ec[7]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", ec[7], et[7]);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (ec[8]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", ec[8], et[8]);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
