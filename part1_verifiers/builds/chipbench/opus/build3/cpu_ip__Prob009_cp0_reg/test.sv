`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
    logic [31:0] data_o_ref;
    logic [31:0] data_o_dut;
    logic [31:0] count_o_ref;
    logic [31:0] count_o_dut;
    logic [31:0] compare_o_ref;
    logic [31:0] compare_o_dut;
    logic [31:0] status_o_ref;
    logic [31:0] status_o_dut;
    logic [31:0] cause_o_ref;
    logic [31:0] cause_o_dut;
    logic [31:0] epc_o_ref;
    logic [31:0] epc_o_dut;
    logic [31:0] config_o_ref;
    logic [31:0] config_o_dut;
    logic [31:0] prid_o_ref;
    logic [31:0] prid_o_dut;
    logic timer_int_o_ref;
    logic timer_int_o_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_data_o = 0, errortime_data_o = 0;
    int errors_count_o = 0, errortime_count_o = 0;
    int errors_compare_o = 0, errortime_compare_o = 0;
    int errors_status_o = 0, errortime_status_o = 0;
    int errors_cause_o = 0, errortime_cause_o = 0;
    int errors_epc_o = 0, errortime_epc_o = 0;
    int errors_config_o = 0, errortime_config_o = 0;
    int errors_prid_o = 0, errortime_prid_o = 0;
    int errors_timer_int_o = 0, errortime_timer_int_o = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    logic [31:0] exc [0:5];
    logic [4:0]  rd  [0:6];
    initial begin
        exc[0] = 32'h1; exc[1] = 32'h8; exc[2] = 32'ha; exc[3] = 32'hc; exc[4] = 32'hd; exc[5] = 32'he;
        rd[0] = 5'd9; rd[1] = 5'd11; rd[2] = 5'd12; rd[3] = 5'd13; rd[4] = 5'd14; rd[5] = 5'd15; rd[6] = 5'd16;
    end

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

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((data_o_ref ^ data_o_dut ^ data_o_ref) === data_o_ref)) begin
                if (errors_data_o == 0) errortime_data_o = $time;
                errors_data_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output data_o: expected %h, got %h", $time, data_o_ref, data_o_dut);
            end

            if ((!rst) && !((count_o_ref ^ count_o_dut ^ count_o_ref) === count_o_ref)) begin
                if (errors_count_o == 0) errortime_count_o = $time;
                errors_count_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output count_o: expected %h, got %h", $time, count_o_ref, count_o_dut);
            end

            if ((!rst) && !((compare_o_ref ^ compare_o_dut ^ compare_o_ref) === compare_o_ref)) begin
                if (errors_compare_o == 0) errortime_compare_o = $time;
                errors_compare_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output compare_o: expected %h, got %h", $time, compare_o_ref, compare_o_dut);
            end

            if ((!rst) && !((status_o_ref ^ status_o_dut ^ status_o_ref) === status_o_ref)) begin
                if (errors_status_o == 0) errortime_status_o = $time;
                errors_status_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output status_o: expected %h, got %h", $time, status_o_ref, status_o_dut);
            end

            if ((!rst) && !((cause_o_ref ^ cause_o_dut ^ cause_o_ref) === cause_o_ref)) begin
                if (errors_cause_o == 0) errortime_cause_o = $time;
                errors_cause_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output cause_o: expected %h, got %h", $time, cause_o_ref, cause_o_dut);
            end

            if ((!rst) && !((epc_o_ref ^ epc_o_dut ^ epc_o_ref) === epc_o_ref)) begin
                if (errors_epc_o == 0) errortime_epc_o = $time;
                errors_epc_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output epc_o: expected %h, got %h", $time, epc_o_ref, epc_o_dut);
            end

            if ((!rst) && !((config_o_ref ^ config_o_dut ^ config_o_ref) === config_o_ref)) begin
                if (errors_config_o == 0) errortime_config_o = $time;
                errors_config_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output config_o: expected %h, got %h", $time, config_o_ref, config_o_dut);
            end

            if ((!rst) && !((prid_o_ref ^ prid_o_dut ^ prid_o_ref) === prid_o_ref)) begin
                if (errors_prid_o == 0) errortime_prid_o = $time;
                errors_prid_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output prid_o: expected %h, got %h", $time, prid_o_ref, prid_o_dut);
            end

            if ((!rst) && !((timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref) === timer_int_o_ref)) begin
                if (errors_timer_int_o == 0) errortime_timer_int_o = $time;
                errors_timer_int_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output timer_int_o: expected %h, got %h", $time, timer_int_o_ref, timer_int_o_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 0; is_in_delayslot_i = 0;
        check_en = 1'b1;
        repeat (3) @(negedge clk);
        rst = 0;
        for (int i = 0; i < 6000; i++) begin
            int r;
            // ---- reset now and then (registered outputs are not compared while rst=1)
            if (rst) rst = ($urandom_range(0, 1) == 0);
            else if (i % 1500 == 1499 || $urandom_range(0, 999) == 0) rst = 1;
            // ---- exception input
            r = $urandom_range(0, 99);
            if (r < 70)      excepttype_i = 32'h0;
            else if (r < 94) excepttype_i = exc[$urandom_range(0, 5)];
            else             excepttype_i = (r < 97) ? $urandom : $urandom_range(2, 15);
            current_inst_addr_i = $urandom;
            is_in_delayslot_i = $urandom;
            if ($urandom_range(0, 7) == 0) int_i = $urandom;
            // ---- register write
            we_i = ($urandom_range(0, 99) < 35);
            r = $urandom_range(0, 99);
            if (r < 18)      waddr_i = 5'd9;
            else if (r < 40) waddr_i = 5'd11;
            else if (r < 58) waddr_i = 5'd12;
            else if (r < 76) waddr_i = 5'd13;
            else if (r < 92) waddr_i = 5'd14;
            else             waddr_i = $urandom;
            data_i = $urandom;
            if (waddr_i == 5'd11 && $urandom_range(0, 2) != 0) data_i = count_o_ref + $urandom_range(1, 12);
            if (waddr_i == 5'd9  && $urandom_range(0, 2) != 0) data_i = compare_o_ref - $urandom_range(0, 12);
            if (waddr_i == 5'd11 && $urandom_range(0, 9) == 0) data_i = 0;
            if (waddr_i == 5'd12 && $urandom_range(0, 1)) data_i[1] = 1'b0;   // EXL cleared often
            // avoid unspecified priorities: no Status/Cause/EPC write together with an exception/ERET,
            // no Compare write in the cycle where the timer condition fires
            if ((excepttype_i == 32'h1 || excepttype_i == 32'h8 || excepttype_i == 32'ha || excepttype_i == 32'hc ||
                 excepttype_i == 32'hd || excepttype_i == 32'he) && (waddr_i == 5'd12 || waddr_i == 5'd13 || waddr_i == 5'd14))
                we_i = 1'b0;
            if (waddr_i == 5'd11 && compare_o_ref != 0 && count_o_ref == compare_o_ref) we_i = 1'b0;
            // ---- read address
            r = $urandom_range(0, 99);
            if (r < 90) raddr_i = rd[$urandom_range(0, 6)];
            else        raddr_i = $urandom;
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_data_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", errors_data_o, errortime_data_o);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (errors_count_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", errors_count_o, errortime_count_o);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (errors_compare_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", errors_compare_o, errortime_compare_o);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (errors_status_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", errors_status_o, errortime_status_o);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (errors_cause_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", errors_cause_o, errortime_cause_o);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (errors_epc_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", errors_epc_o, errortime_epc_o);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (errors_config_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", errors_config_o, errortime_config_o);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (errors_prid_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", errors_prid_o, errortime_prid_o);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (errors_timer_int_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", errors_timer_int_o, errortime_timer_int_o);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
