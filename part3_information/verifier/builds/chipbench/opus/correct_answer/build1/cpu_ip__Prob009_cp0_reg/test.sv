`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  we_i;
    reg  [4:0] waddr_i;
    reg  [4:0] raddr_i;
    reg  [31:0] data_i;
    reg  [31:0] excepttype_i;
    reg  [5:0] int_i;
    reg  [31:0] current_inst_addr_i;
    reg  is_in_delayslot_i;
    wire [31:0] data_o_ref;
    wire [31:0] data_o_dut;
    wire [31:0] count_o_ref;
    wire [31:0] count_o_dut;
    wire [31:0] compare_o_ref;
    wire [31:0] compare_o_dut;
    wire [31:0] status_o_ref;
    wire [31:0] status_o_dut;
    wire [31:0] cause_o_ref;
    wire [31:0] cause_o_dut;
    wire [31:0] epc_o_ref;
    wire [31:0] epc_o_dut;
    wire [31:0] config_o_ref;
    wire [31:0] config_o_dut;
    wire [31:0] prid_o_ref;
    wire [31:0] prid_o_dut;
    wire timer_int_o_ref;
    wire timer_int_o_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_data_o = 0, errt_data_o = 0;
    reg en_data_o = 1'b1;     // per-output compare enable
    integer err_count_o = 0, errt_count_o = 0;
    reg en_count_o = 1'b1;     // per-output compare enable
    integer err_compare_o = 0, errt_compare_o = 0;
    reg en_compare_o = 1'b1;     // per-output compare enable
    integer err_status_o = 0, errt_status_o = 0;
    reg en_status_o = 1'b1;     // per-output compare enable
    integer err_cause_o = 0, errt_cause_o = 0;
    reg en_cause_o = 1'b1;     // per-output compare enable
    integer err_epc_o = 0, errt_epc_o = 0;
    reg en_epc_o = 1'b1;     // per-output compare enable
    integer err_config_o = 0, errt_config_o = 0;
    reg en_config_o = 1'b1;     // per-output compare enable
    integer err_prid_o = 0, errt_prid_o = 0;
    reg en_prid_o = 1'b1;     // per-output compare enable
    integer err_timer_int_o = 0, errt_timer_int_o = 0;
    reg en_timer_int_o = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_data_o && (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref))) begin
                    if (err_data_o == 0) errt_data_o = $time;
                    err_data_o = err_data_o + 1; bad = 1'b1;
                end
                if (en_count_o && (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref))) begin
                    if (err_count_o == 0) errt_count_o = $time;
                    err_count_o = err_count_o + 1; bad = 1'b1;
                end
                if (en_compare_o && (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref))) begin
                    if (err_compare_o == 0) errt_compare_o = $time;
                    err_compare_o = err_compare_o + 1; bad = 1'b1;
                end
                if (en_status_o && (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref))) begin
                    if (err_status_o == 0) errt_status_o = $time;
                    err_status_o = err_status_o + 1; bad = 1'b1;
                end
                if (en_cause_o && (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref))) begin
                    if (err_cause_o == 0) errt_cause_o = $time;
                    err_cause_o = err_cause_o + 1; bad = 1'b1;
                end
                if (en_epc_o && (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref))) begin
                    if (err_epc_o == 0) errt_epc_o = $time;
                    err_epc_o = err_epc_o + 1; bad = 1'b1;
                end
                if (en_config_o && (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref))) begin
                    if (err_config_o == 0) errt_config_o = $time;
                    err_config_o = err_config_o + 1; bad = 1'b1;
                end
                if (en_prid_o && (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref))) begin
                    if (err_prid_o == 0) errt_prid_o = $time;
                    err_prid_o = err_prid_o + 1; bad = 1'b1;
                end
                if (en_timer_int_o && (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref))) begin
                    if (err_timer_int_o == 0) errt_timer_int_o = $time;
                    err_timer_int_o = err_timer_int_o + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, n, r;
    reg [31:0] codes [0:5];
    reg conflict;

    // registered outputs are only compared while rst is low (sync or async reset both accepted)
    always @(*) begin
        en_count_o = !rst; en_compare_o = !rst; en_status_o = !rst; en_cause_o = !rst;
        en_epc_o = !rst; en_config_o = !rst; en_prid_o = !rst; en_timer_int_o = !rst;
    end

    task rand_inputs;
        begin
            // exception type
            r = {$random} % 100;
            if (r < 65)       excepttype_i = 32'h0;
            else if (r < 92)  excepttype_i = codes[{$random} % 6];
            else if (r < 97)  excepttype_i = {$random} % 16;
            else              excepttype_i = $random;
            is_in_delayslot_i = $random;
            current_inst_addr_i = ($random & 1) ? ($random & 32'hFFFF_FFFC) : $random;
            raddr_i = (({$random} % 5) != 0) ? (9 + {$random} % 8) : $random;
            if (raddr_i == 5'd10) raddr_i = 5'd13;
            if (({$random} % 5) == 0) int_i = $random;
            // writes
            we_i = (({$random} % 10) < 3);
            r = {$random} % 10;
            case (r)
                0, 1: waddr_i = 5'd9;
                2, 3: waddr_i = 5'd11;
                4, 5: waddr_i = 5'd12;
                6:    waddr_i = 5'd14;
                7:    waddr_i = 5'd13;
                default: waddr_i = $random;
            endcase
            data_i = $random;
            if (waddr_i == 5'd11) begin
                case ({$random} % 4)
                    0: data_i = count_o_ref + 1 + {$random} % 6;     // timer will fire soon
                    1: data_i = 32'd0;                               // compare 0: no timer
                    default: data_i = $random;
                endcase
            end
            if (waddr_i == 5'd9 && ({$random} % 3) == 0)
                data_i = (compare_o_ref != 0) ? compare_o_ref - ({$random} % 4) : 32'hFFFF_FFFE;
            if (waddr_i == 5'd12 && ($random & 1))
                data_i = status_o_ref ^ (32'h1 << ({$random} % 32));
            // conflicts the task does not resolve -> avoided
            conflict = we_i && (waddr_i == 5'd12 || waddr_i == 5'd13 || waddr_i == 5'd14) &&
                       (excepttype_i == 32'h1 || excepttype_i == 32'h8 || excepttype_i == 32'ha ||
                        excepttype_i == 32'hc || excepttype_i == 32'hd || excepttype_i == 32'he);
            if (conflict) excepttype_i = 32'h0;
            if (we_i && waddr_i == 5'd11 && compare_o_ref != 0 && count_o_ref == compare_o_ref)
                waddr_i = 5'd12;
            if (we_i && waddr_i == 5'd12 &&
                (excepttype_i == 32'h1 || excepttype_i == 32'h8 || excepttype_i == 32'ha ||
                 excepttype_i == 32'hc || excepttype_i == 32'hd || excepttype_i == 32'he))
                excepttype_i = 32'h0;
            if (we_i && waddr_i == 5'd13) begin
                // only the current value is written (writable bits not specified), int_i kept
                data_i = cause_o_ref;
                int_i = cause_o_ref[15:10];
            end
        end
    endtask

    initial begin
        codes[0] = 32'h1; codes[1] = 32'h8; codes[2] = 32'ha; codes[3] = 32'hc; codes[4] = 32'hd; codes[5] = 32'he;
        rst = 1'b1; we_i = 1'b0; waddr_i = 5'd0; raddr_i = 5'd9; data_i = 32'd0; excepttype_i = 32'd0;
        int_i = 6'd0; current_inst_addr_i = 32'h0; is_in_delayslot_i = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); @(posedge clk);
        #1 rst = 1'b0;
        // directed: read all registers after reset
        for (i = 0; i < 32; i = i + 1) begin @(posedge clk); #1 raddr_i = i; end
        // directed: timer
        @(posedge clk); #1 we_i = 1'b1; waddr_i = 5'd11; data_i = count_o_ref + 5;
        @(posedge clk); #1 we_i = 1'b0; raddr_i = 5'd9;
        repeat (10) @(posedge clk);
        #1 we_i = 1'b1; waddr_i = 5'd11; data_i = 32'd0;      // clears timer, compare=0
        @(posedge clk); #1 we_i = 1'b1; waddr_i = 5'd9; data_i = 32'hFFFF_FFFD;   // count wraps, compare 0 -> no timer
        @(posedge clk); #1 we_i = 1'b0;
        repeat (6) @(posedge clk);
        // directed: exceptions with EXL handling
        #1 excepttype_i = 32'h8; is_in_delayslot_i = 1'b0; current_inst_addr_i = 32'h100; raddr_i = 5'd14;
        @(posedge clk); #1 excepttype_i = 32'ha; is_in_delayslot_i = 1'b1; current_inst_addr_i = 32'h200;  // EXL=1: epc kept
        @(posedge clk); #1 excepttype_i = 32'h1; is_in_delayslot_i = 1'b1; current_inst_addr_i = 32'h300;  // interrupt: epc updated
        @(posedge clk); #1 excepttype_i = 32'he; raddr_i = 5'd12;                                          // ERET
        @(posedge clk); #1 excepttype_i = 32'hd; is_in_delayslot_i = 1'b1; current_inst_addr_i = 32'h400; raddr_i = 5'd13;
        @(posedge clk); #1 excepttype_i = 32'h5;
        @(posedge clk); #1 excepttype_i = 32'h0;
        @(posedge clk);
        // random
        for (i = 0; i < 6000; i = i + 1) begin
            @(posedge clk);
            #1;
            if (({$random} % 300) == 0) begin
                rst = 1'b1;
                n = 1 + {$random} % 3;
                repeat (n) begin rand_inputs(); @(posedge clk); #1; end
                rst = 1'b0;
            end
            rand_inputs();
        end
        @(posedge clk); @(posedge clk);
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
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
