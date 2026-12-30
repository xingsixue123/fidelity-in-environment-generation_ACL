`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    wire  [31:0] data_o_ref;
    wire  [31:0] data_o_dut;
    wire  [31:0] count_o_ref;
    wire  [31:0] count_o_dut;
    wire  [31:0] compare_o_ref;
    wire  [31:0] compare_o_dut;
    wire  [31:0] status_o_ref;
    wire  [31:0] status_o_dut;
    wire  [31:0] cause_o_ref;
    wire  [31:0] cause_o_dut;
    wire  [31:0] epc_o_ref;
    wire  [31:0] epc_o_dut;
    wire  [31:0] config_o_ref;
    wire  [31:0] config_o_dut;
    wire  [31:0] prid_o_ref;
    wire  [31:0] prid_o_dut;
    wire  timer_int_o_ref;
    wire  timer_int_o_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_data_o = 0, errt_data_o = 0;
    integer err_count_o = 0, errt_count_o = 0;
    integer err_compare_o = 0, errt_compare_o = 0;
    integer err_status_o = 0, errt_status_o = 0;
    integer err_cause_o = 0, errt_cause_o = 0;
    integer err_epc_o = 0, errt_epc_o = 0;
    integer err_config_o = 0, errt_config_o = 0;
    integer err_prid_o = 0, errt_prid_o = 0;
    integer err_timer_int_o = 0, errt_timer_int_o = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref),
        .count_o(count_o_ref),
        .compare_o(compare_o_ref),
        .status_o(status_o_ref),
        .cause_o(cause_o_ref),
        .epc_o(epc_o_ref),
        .config_o(config_o_ref),
        .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut),
        .count_o(count_o_dut),
        .compare_o(compare_o_dut),
        .status_o(status_o_dut),
        .cause_o(cause_o_dut),
        .epc_o(epc_o_dut),
        .config_o(config_o_dut),
        .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref)) begin   // reference X bits = don't care
                if (err_data_o == 0) errt_data_o = $time;
                err_data_o = err_data_o + 1;
                bad = 1'b1;
            end
            if (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref)) begin   // reference X bits = don't care
                if (err_count_o == 0) errt_count_o = $time;
                err_count_o = err_count_o + 1;
                bad = 1'b1;
            end
            if (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref)) begin   // reference X bits = don't care
                if (err_compare_o == 0) errt_compare_o = $time;
                err_compare_o = err_compare_o + 1;
                bad = 1'b1;
            end
            if (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref)) begin   // reference X bits = don't care
                if (err_status_o == 0) errt_status_o = $time;
                err_status_o = err_status_o + 1;
                bad = 1'b1;
            end
            if (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref)) begin   // reference X bits = don't care
                if (err_cause_o == 0) errt_cause_o = $time;
                err_cause_o = err_cause_o + 1;
                bad = 1'b1;
            end
            if (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref)) begin   // reference X bits = don't care
                if (err_epc_o == 0) errt_epc_o = $time;
                err_epc_o = err_epc_o + 1;
                bad = 1'b1;
            end
            if (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref)) begin   // reference X bits = don't care
                if (err_config_o == 0) errt_config_o = $time;
                err_config_o = err_config_o + 1;
                bad = 1'b1;
            end
            if (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref)) begin   // reference X bits = don't care
                if (err_prid_o == 0) errt_prid_o = $time;
                err_prid_o = err_prid_o + 1;
                bad = 1'b1;
            end
            if (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref)) begin   // reference X bits = don't care
                if (err_timer_int_o == 0) errt_timer_int_o = $time;
                err_timer_int_o = err_timer_int_o + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    reg [4:0] addrs [0:9];
    reg [31:0] codes [0:9];
    task automatic cycle_rand(input integer exc_rate, input integer we_rate);
        reg [31:0] e;
        @(negedge clk);
        raddr_i = ($urandom % 8 == 0) ? 5'($urandom) : addrs[$urandom % 7];
        int_i = ($urandom % 4 == 0) ? 6'($urandom) : int_i;
        current_inst_addr_i = {$urandom} & 32'hFFFF_FFFC;
        is_in_delayslot_i = $urandom;
        e = 0;
        if ($urandom % 100 < exc_rate) e = codes[$urandom % 10];
        excepttype_i = e;
        we_i = ($urandom % 100 < we_rate);
        waddr_i = ($urandom % 10 == 0) ? 5'($urandom) : addrs[$urandom % 5];
        case ($urandom % 4)
            0: data_i = $urandom;
            1: data_i = count_o_ref + 2 + $urandom % 12;     // COMPARE/COUNT near the current count
            2: data_i = {$urandom} & 32'h1000_00FF;          // STATUS-like values (EXL random)
            default: data_i = {$urandom} & 32'h00C0_0300;    // CAUSE writable bits
        endcase
        // not specified: a register write and an exception updating the same register in one cycle
        if (we_i && (e == 1 || e == 8 || e == 10 || e == 12 || e == 13 || e == 14) &&
            (waddr_i == 5'd12 || waddr_i == 5'd13 || waddr_i == 5'd14)) waddr_i = 5'd9;
        // not specified: COMPARE write on the very edge where count == compare (timer set vs clear)
        if (we_i && waddr_i == 5'd11 && compare_o_ref != 0 && count_o_ref == compare_o_ref) waddr_i = 5'd9;
    endtask
    task automatic tb_reset(input integer ncyc);
        @(negedge clk); rst = 1'b1;
        repeat (ncyc) begin @(negedge clk); raddr_i = $urandom; we_i = $urandom; waddr_i = $urandom; excepttype_i = $urandom % 16; end
        rst = 1'b0;
    endtask

    initial begin : stimulus

        integer k;
        addrs[0] = 9; addrs[1] = 11; addrs[2] = 12; addrs[3] = 13; addrs[4] = 14; addrs[5] = 15; addrs[6] = 16;
        codes[0] = 32'h1; codes[1] = 32'h8; codes[2] = 32'ha; codes[3] = 32'hd; codes[4] = 32'hc;
        codes[5] = 32'he; codes[6] = 32'he; codes[7] = 32'h2; codes[8] = 32'h100; codes[9] = 32'h1;
        rst = 1'b1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (3) begin @(negedge clk); raddr_i = $urandom; end
        rst = 1'b0;
        // read every register after reset
        for (k = 0; k < 7; k = k + 1) begin @(negedge clk); raddr_i = addrs[k]; end
        // timer: compare = count + 5, wait, then clear by writing compare
        @(negedge clk); we_i = 1; waddr_i = 11; data_i = count_o_ref + 6; raddr_i = 11;
        @(negedge clk); we_i = 0; repeat (8) @(negedge clk);
        @(negedge clk); we_i = 1; waddr_i = 11; data_i = 0; @(negedge clk); we_i = 0; repeat (3) @(negedge clk);
        // count write
        @(negedge clk); we_i = 1; waddr_i = 9; data_i = 32'hFFFF_FFFD; raddr_i = 9; @(negedge clk); we_i = 0; repeat (5) @(negedge clk);
        // exceptions with EXL = 0 and EXL = 1, delay slot or not, then ERET
        @(negedge clk); excepttype_i = 8; current_inst_addr_i = 32'h100; is_in_delayslot_i = 1; raddr_i = 14;
        @(negedge clk); excepttype_i = 10; current_inst_addr_i = 32'h200; is_in_delayslot_i = 0;   // EXL=1: epc/BD kept
        @(negedge clk); excepttype_i = 1; current_inst_addr_i = 32'h300; is_in_delayslot_i = 0;    // interrupt: epc always
        @(negedge clk); excepttype_i = 14; raddr_i = 12;
        @(negedge clk); excepttype_i = 13; current_inst_addr_i = 32'h400; is_in_delayslot_i = 0; raddr_i = 13;
        @(negedge clk); excepttype_i = 14;
        @(negedge clk); excepttype_i = 12; current_inst_addr_i = 32'h500; is_in_delayslot_i = 1;
        @(negedge clk); excepttype_i = 3; @(negedge clk); excepttype_i = 0;
        // interrupt inputs
        repeat (6) begin @(negedge clk); int_i = $urandom; raddr_i = 13; end
        for (k = 0; k < 5000; k = k + 1) begin
            cycle_rand((k / 1000) % 2 ? 30 : 8, 30);
            if (k % 1200 == 1100) tb_reset(1 + $urandom % 3);
        end
        @(negedge clk); we_i = 0; excepttype_i = 0; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_data_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", err_data_o, errt_data_o);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (err_count_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", err_count_o, errt_count_o);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (err_compare_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", err_compare_o, errt_compare_o);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (err_status_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", err_status_o, errt_status_o);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (err_cause_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", err_cause_o, errt_cause_o);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (err_epc_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", err_epc_o, errt_epc_o);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (err_config_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", err_config_o, errt_config_o);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (err_prid_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", err_prid_o, errt_prid_o);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (err_timer_int_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", err_timer_int_o, errt_timer_int_o);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
