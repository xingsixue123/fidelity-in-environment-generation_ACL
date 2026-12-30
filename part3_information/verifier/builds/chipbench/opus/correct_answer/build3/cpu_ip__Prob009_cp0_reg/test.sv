`timescale 1 ps/1 ps

// CP0 registers: random traffic (register writes to COUNT/COMPARE/STATUS/EPC and to non-writable
// addresses, exceptions 0x1/0x8/0xa/0xc/0xd, ERET 0xe and other codes, delay-slot flag, interrupts, all read
// addresses), explicit timer scenarios (COUNT/COMPARE set up so that they meet, COMPARE=0, wrap-around) and resets.
// Never stimulated (unspecified): writes to CAUSE (13); a STATUS/EPC write in the same cycle as an exception/ERET.
// Reset may be synchronous or asynchronous: register outputs are not compared until one edge in reset has passed;
// data_o must be 0 whenever rst=1.
module tb();
    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    wire [31:0] data_o_ref, data_o_dut;
    wire [31:0] count_o_ref, count_o_dut;
    wire [31:0] compare_o_ref, compare_o_dut;
    wire [31:0] status_o_ref, status_o_dut;
    wire [31:0] cause_o_ref, cause_o_dut;
    wire [31:0] epc_o_ref, epc_o_dut;
    wire [31:0] config_o_ref, config_o_dut;
    wire [31:0] prid_o_ref, prid_o_dut;
    wire timer_int_o_ref, timer_int_o_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

    int errors = 0, samples = 0;
    int errc[9]; int errt[9];
    bit chk_en = 0;
    bit en_data_o = 1;
    bit en_count_o = 1;
    bit en_compare_o = 1;
    bit en_status_o = 1;
    bit en_cause_o = 1;
    bit en_epc_o = 1;
    bit en_config_o = 1;
    bit en_prid_o = 1;
    bit en_timer_int_o = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_data_o && data_o_ref !== 'x && data_o_ref !== data_o_dut) note(0, bad);
            if (en_count_o && count_o_ref !== 'x && count_o_ref !== count_o_dut) note(1, bad);
            if (en_compare_o && compare_o_ref !== 'x && compare_o_ref !== compare_o_dut) note(2, bad);
            if (en_status_o && status_o_ref !== 'x && status_o_ref !== status_o_dut) note(3, bad);
            if (en_cause_o && cause_o_ref !== 'x && cause_o_ref !== cause_o_dut) note(4, bad);
            if (en_epc_o && epc_o_ref !== 'x && epc_o_ref !== epc_o_dut) note(5, bad);
            if (en_config_o && config_o_ref !== 'x && config_o_ref !== config_o_dut) note(6, bad);
            if (en_prid_o && prid_o_ref !== 'x && prid_o_ref !== prid_o_dut) note(7, bad);
            if (en_timer_int_o && timer_int_o_ref !== 'x && timer_int_o_ref !== timer_int_o_dut) note(8, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic regs_en(input bit v);
        en_count_o = v;
        en_compare_o = v;
        en_status_o = v;
        en_cause_o = v;
        en_epc_o = v;
        en_config_o = v;
        en_prid_o = v;
        en_timer_int_o = v;
    endtask
    task automatic do_reset(input int n);
        rst = 1; we_i = 0; excepttype_i = 0; regs_en(0);
        @(posedge clk); #1 regs_en(1);
        repeat (n) @(negedge clk);
        rst = 0;
    endtask
    task automatic rand_cycle();
        int e;
        we_i = ($urandom_range(0, 9) < 3);
        case ($urandom_range(0, 9))
            0, 1: waddr_i = 5'd9;
            2, 3: waddr_i = 5'd11;
            4, 5: waddr_i = 5'd12;
            6, 7: waddr_i = 5'd14;
            8: waddr_i = 5'd15 + $urandom_range(0, 1);
            default: begin waddr_i = $urandom; if (waddr_i == 5'd13) waddr_i = 5'd3; end
        endcase
        data_i = $urandom;
        if (waddr_i == 5'd12 && $urandom_range(0, 1)) data_i[1] = 1'b0;
        e = $urandom_range(0, 19);
        case (e)
            0, 1: excepttype_i = 32'h1;
            2: excepttype_i = 32'h8;
            3: excepttype_i = 32'ha;
            4: excepttype_i = 32'hc;
            5: excepttype_i = 32'hd;
            6, 7: excepttype_i = 32'he;
            8: excepttype_i = $urandom_range(2, 7);
            9: excepttype_i = $urandom;
            default: excepttype_i = 32'h0;
        endcase
        if (we_i && (waddr_i == 5'd12 || waddr_i == 5'd14) &&
            (excepttype_i == 32'h1 || excepttype_i == 32'h8 || excepttype_i == 32'ha ||
             excepttype_i == 32'hc || excepttype_i == 32'hd || excepttype_i == 32'he))
            excepttype_i = 32'h0;
        int_i = $urandom;
        current_inst_addr_i = $urandom;
        if ($urandom_range(0, 3) == 0) current_inst_addr_i = $urandom_range(0, 3);
        is_in_delayslot_i = $urandom_range(0, 1);
        raddr_i = ($urandom_range(0, 7) == 0) ? 5'($urandom) : 5'(9 + $urandom_range(0, 7));
    endtask
    task automatic timer_scenario();
        logic [31:0] v; int d;
        v = ($urandom_range(0, 3) == 0) ? 32'hFFFFFFFC : $urandom;
        d = $urandom_range(1, 8);
        rand_cycle(); we_i = 1; waddr_i = 5'd9;  data_i = v; excepttype_i = 0; @(negedge clk);
        rand_cycle(); we_i = 1; waddr_i = 5'd11; data_i = ($urandom_range(0, 5) == 0) ? 32'd0 : v + d + 1; excepttype_i = 0;
        @(negedge clk);
        repeat (d + 6) begin rand_cycle(); if (waddr_i == 5'd9 || waddr_i == 5'd11) we_i = 0; @(negedge clk); end
    endtask

    initial begin : stimulus
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (2) @(negedge clk);
        chk_en = 1;
        rst = 0;
        for (int i = 0; i < 400; i++) begin
            if ($urandom_range(0, 59) == 0) do_reset($urandom_range(1, 3));
            if ($urandom_range(0, 9) == 0) timer_scenario();
            else begin
                repeat ($urandom_range(1, 10)) begin rand_cycle(); @(negedge clk); end
            end
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (errc[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", errc[3], errt[3]);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (errc[4]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", errc[4], errt[4]);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (errc[5]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", errc[5], errt[5]);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (errc[6]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", errc[6], errt[6]);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (errc[7]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", errc[7], errt[7]);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (errc[8]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", errc[8], errt[8]);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
