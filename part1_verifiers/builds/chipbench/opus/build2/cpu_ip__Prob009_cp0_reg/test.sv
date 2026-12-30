`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_data_o = 0; int tb_errtime_data_o = 0; bit tb_en_data_o = 1;
    int tb_err_count_o = 0; int tb_errtime_count_o = 0; bit tb_en_count_o = 1;
    int tb_err_compare_o = 0; int tb_errtime_compare_o = 0; bit tb_en_compare_o = 1;
    int tb_err_status_o = 0; int tb_errtime_status_o = 0; bit tb_en_status_o = 1;
    int tb_err_cause_o = 0; int tb_errtime_cause_o = 0; bit tb_en_cause_o = 1;
    int tb_err_epc_o = 0; int tb_errtime_epc_o = 0; bit tb_en_epc_o = 1;
    int tb_err_config_o = 0; int tb_errtime_config_o = 0; bit tb_en_config_o = 1;
    int tb_err_prid_o = 0; int tb_errtime_prid_o = 0; bit tb_en_prid_o = 1;
    int tb_err_timer_int_o = 0; int tb_errtime_timer_int_o = 0; bit tb_en_timer_int_o = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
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


    // registered outputs are not compared in the first cycle after rst rises (sync or async reset)
    task automatic tb_mask_regs(input bit m);
        tb_en_count_o = !m;
        tb_en_compare_o = !m;
        tb_en_status_o = !m;
        tb_en_cause_o = !m;
        tb_en_epc_o = !m;
        tb_en_config_o = !m;
        tb_en_prid_o = !m;
        tb_en_timer_int_o = !m;
    endtask

    function automatic logic [31:0] tb_exc();
        case ($urandom_range(0,19))
            0, 1: return 32'h1;
            2, 3: return 32'h8;
            4: return 32'ha;
            5: return 32'hc;
            6: return 32'hd;
            7, 8, 9: return 32'he;
            10: return 32'h2;
            11: return $urandom;
            default: return 32'h0;
        endcase
    endfunction

    function automatic logic [4:0] tb_raddr();
        case ($urandom_range(0,9))
            0, 1: return 5'd9;
            2: return 5'd11;
            3: return 5'd12;
            4, 5: return 5'd13;
            6: return 5'd14;
            7: return 5'd15;
            8: return 5'd16;
            default: return $urandom;
        endcase
    endfunction

    // inputs change 1 ps after the rising edge (outputs of the reference already updated)
    task automatic tb_cycle(input bit allow_rst);
        logic [31:0] exc;
        @(posedge clk); #1;
        tb_mask_regs(0);
        if (allow_rst && $urandom_range(0,199) == 0) begin
            rst = 1; tb_mask_regs(1);
            we_i = 0; excepttype_i = 0;
            @(posedge clk); #1; tb_mask_regs(0);
            @(posedge clk); #1; rst = 0;
        end
        exc = tb_exc();
        excepttype_i = exc;
        int_i = ($urandom_range(0,3) == 0) ? $urandom : int_i;
        current_inst_addr_i = $urandom & 32'hFFFF_FFFC;
        is_in_delayslot_i = $urandom;
        raddr_i = tb_raddr();
        // register writes only in cycles without an exception/ERET (priority between the two is
        // not specified); CAUSE is never written (its writable bits are not specified)
        we_i = 0; waddr_i = $urandom; data_i = $urandom;
        if (!(exc == 32'h1 || exc == 32'h8 || exc == 32'ha || exc == 32'hc || exc == 32'hd || exc == 32'he) && $urandom_range(0,2) == 0) begin
            we_i = 1;
            case ($urandom_range(0,11))
                0, 1, 2: begin waddr_i = 5'd11; data_i = count_o_ref + $urandom_range(2,25); end
                3: begin waddr_i = 5'd11; data_i = ($urandom_range(0,1)) ? 32'd0 : $urandom; end
                4, 5: begin waddr_i = 5'd9; data_i = ($urandom_range(0,1)) ? compare_o_ref - $urandom_range(0,6) : $urandom; end
                6, 7: begin waddr_i = 5'd12; data_i = $urandom; end
                8: begin waddr_i = 5'd14; data_i = $urandom; end
                9: begin waddr_i = 5'd15 + $urandom_range(0,1); data_i = $urandom; end
                default: begin waddr_i = $urandom; if (waddr_i == 5'd13) waddr_i = 5'd0; end
            endcase
            // a COMPARE write on the edge where the timer condition holds is not specified
            if (waddr_i == 5'd11 && compare_o_ref != 0 && count_o_ref == compare_o_ref) we_i = 0;
        end
        if (we_i == 0) waddr_i = $urandom;
    endtask


    RefModule good1 (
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

    TopModule top_module1 (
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

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_data_o && $isunknown(data_o_ref)) tb_refx++;
        if (tb_en_data_o && (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref))) begin
            if (tb_err_data_o == 0) tb_errtime_data_o = $time;
            tb_err_data_o++;
            tb_any = 1'b1;
        end
        if (tb_en_count_o && $isunknown(count_o_ref)) tb_refx++;
        if (tb_en_count_o && (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref))) begin
            if (tb_err_count_o == 0) tb_errtime_count_o = $time;
            tb_err_count_o++;
            tb_any = 1'b1;
        end
        if (tb_en_compare_o && $isunknown(compare_o_ref)) tb_refx++;
        if (tb_en_compare_o && (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref))) begin
            if (tb_err_compare_o == 0) tb_errtime_compare_o = $time;
            tb_err_compare_o++;
            tb_any = 1'b1;
        end
        if (tb_en_status_o && $isunknown(status_o_ref)) tb_refx++;
        if (tb_en_status_o && (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref))) begin
            if (tb_err_status_o == 0) tb_errtime_status_o = $time;
            tb_err_status_o++;
            tb_any = 1'b1;
        end
        if (tb_en_cause_o && $isunknown(cause_o_ref)) tb_refx++;
        if (tb_en_cause_o && (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref))) begin
            if (tb_err_cause_o == 0) tb_errtime_cause_o = $time;
            tb_err_cause_o++;
            tb_any = 1'b1;
        end
        if (tb_en_epc_o && $isunknown(epc_o_ref)) tb_refx++;
        if (tb_en_epc_o && (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref))) begin
            if (tb_err_epc_o == 0) tb_errtime_epc_o = $time;
            tb_err_epc_o++;
            tb_any = 1'b1;
        end
        if (tb_en_config_o && $isunknown(config_o_ref)) tb_refx++;
        if (tb_en_config_o && (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref))) begin
            if (tb_err_config_o == 0) tb_errtime_config_o = $time;
            tb_err_config_o++;
            tb_any = 1'b1;
        end
        if (tb_en_prid_o && $isunknown(prid_o_ref)) tb_refx++;
        if (tb_en_prid_o && (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref))) begin
            if (tb_err_prid_o == 0) tb_errtime_prid_o = $time;
            tb_err_prid_o++;
            tb_any = 1'b1;
        end
        if (tb_en_timer_int_o && $isunknown(timer_int_o_ref)) tb_refx++;
        if (tb_en_timer_int_o && (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref))) begin
            if (tb_err_timer_int_o == 0) tb_errtime_timer_int_o = $time;
            tb_err_timer_int_o++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 0; is_in_delayslot_i = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #1 rst = 0;
        // directed: read every register after reset
        for (int a = 9; a <= 16; a++) begin @(posedge clk); #1 raddr_i = a; end
        // timer: compare = count + 5, wait, then clear by writing compare
        @(posedge clk); #1 we_i = 1; waddr_i = 11; data_i = count_o_ref + 5; raddr_i = 11;
        @(posedge clk); #1 we_i = 0; raddr_i = 9;
        repeat (8) @(posedge clk);
        #1 we_i = 1; waddr_i = 11; data_i = 0;
        @(posedge clk); #1 we_i = 0;
        // exception in delay slot, then a second exception while EXL=1 (EPC/BD kept), interrupt (EPC always)
        @(posedge clk); #1 excepttype_i = 32'h8; current_inst_addr_i = 32'h0000_1000; is_in_delayslot_i = 1; raddr_i = 14;
        @(posedge clk); #1 excepttype_i = 32'hd; current_inst_addr_i = 32'h0000_2000; is_in_delayslot_i = 0; raddr_i = 13;
        @(posedge clk); #1 excepttype_i = 32'h1; current_inst_addr_i = 32'h0000_3000; is_in_delayslot_i = 0; raddr_i = 12;
        @(posedge clk); #1 excepttype_i = 32'he; raddr_i = 12;
        @(posedge clk); #1 excepttype_i = 32'hc; current_inst_addr_i = 32'h0000_4000; is_in_delayslot_i = 1; int_i = 6'h2A;
        @(posedge clk); #1 excepttype_i = 32'h0; raddr_i = 13;
        @(posedge clk); #1 excepttype_i = 32'h5; raddr_i = 14;      // unlisted code: no change
        @(posedge clk); #1 excepttype_i = 32'h0;
        repeat (2) @(posedge clk);
        // random traffic
        repeat (4000) tb_cycle(1);
        @(posedge clk); #1 we_i = 0; excepttype_i = 0;
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_data_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", tb_err_data_o, tb_errtime_data_o);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (tb_err_count_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", tb_err_count_o, tb_errtime_count_o);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (tb_err_compare_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", tb_err_compare_o, tb_errtime_compare_o);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (tb_err_status_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", tb_err_status_o, tb_errtime_status_o);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (tb_err_cause_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", tb_err_cause_o, tb_errtime_cause_o);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (tb_err_epc_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", tb_err_epc_o, tb_errtime_epc_o);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (tb_err_config_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", tb_err_config_o, tb_errtime_config_o);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (tb_err_prid_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", tb_err_prid_o, tb_errtime_prid_o);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (tb_err_timer_int_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", tb_err_timer_int_o, tb_errtime_timer_int_o);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
