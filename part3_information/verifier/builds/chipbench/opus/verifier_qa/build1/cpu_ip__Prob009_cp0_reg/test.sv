`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_data_o = 0;
    int errortime_data_o = 0;
    int errors_count_o = 0;
    int errortime_count_o = 0;
    int errors_compare_o = 0;
    int errortime_compare_o = 0;
    int errors_status_o = 0;
    int errortime_status_o = 0;
    int errors_cause_o = 0;
    int errortime_cause_o = 0;
    int errors_epc_o = 0;
    int errortime_epc_o = 0;
    int errors_config_o = 0;
    int errortime_config_o = 0;
    int errors_prid_o = 0;
    int errortime_prid_o = 0;
    int errors_timer_int_o = 0;
    int errortime_timer_int_o = 0;

    reg clk = 0;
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

    logic [4:0] rdaddrs [0:6];
    logic [31:0] unlisted [0:7];
    initial begin
        rdaddrs[0] = 5'd9; rdaddrs[1] = 5'd11; rdaddrs[2] = 5'd12; rdaddrs[3] = 5'd13;
        rdaddrs[4] = 5'd14; rdaddrs[5] = 5'd15; rdaddrs[6] = 5'd16;
        unlisted[0] = 32'h2; unlisted[1] = 32'h3; unlisted[2] = 32'h4; unlisted[3] = 32'h9;
        unlisted[4] = 32'hb; unlisted[5] = 32'hf; unlisted[6] = 32'h10; unlisted[7] = 32'h8000000e;
    end
    task automatic idle();
        @(posedge clk) begin we_i <= 1'b0; excepttype_i <= 32'h0; raddr_i <= rdaddrs[$urandom % 7]; end
    endtask
    task automatic wr(input logic [4:0] a, input logic [31:0] d);
        @(posedge clk) begin we_i <= 1'b1; waddr_i <= a; data_i <= d; excepttype_i <= 32'h0; raddr_i <= a; end
    endtask
    task automatic exc(input logic [31:0] t, input logic ds, input logic [31:0] pc);
        @(posedge clk) begin
            we_i <= 1'b0; excepttype_i <= t; is_in_delayslot_i <= ds; current_inst_addr_i <= pc;
            raddr_i <= rdaddrs[$urandom % 7]; data_i <= $urandom; waddr_i <= 5'($urandom);
        end
    endtask
    // absolute distance between count and compare, used to avoid writing COMPARE in the cycle it matches
    function automatic logic far_from_match();
        logic [31:0] d1, d2;
        d1 = compare_o_ref - count_o_ref;
        d2 = count_o_ref - compare_o_ref;
        return (d1 > 32'd8) && (d2 > 32'd8);
    endfunction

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

    wire tb_match = (data_o_ref === (data_o_ref ^ data_o_dut ^ data_o_ref)) && (count_o_ref === (count_o_ref ^ count_o_dut ^ count_o_ref)) && (compare_o_ref === (compare_o_ref ^ compare_o_dut ^ compare_o_ref)) && (status_o_ref === (status_o_ref ^ status_o_dut ^ status_o_ref)) && (cause_o_ref === (cause_o_ref ^ cause_o_dut ^ cause_o_ref)) && (epc_o_ref === (epc_o_ref ^ epc_o_dut ^ epc_o_ref)) && (config_o_ref === (config_o_ref ^ config_o_dut ^ config_o_ref)) && (prid_o_ref === (prid_o_ref ^ prid_o_dut ^ prid_o_ref)) && (timer_int_o_ref === (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(data_o_ref === (data_o_ref ^ data_o_dut ^ data_o_ref))) begin
            if (errors_data_o == 0) errortime_data_o = $time;
            errors_data_o++;
        end
        if (!(count_o_ref === (count_o_ref ^ count_o_dut ^ count_o_ref))) begin
            if (errors_count_o == 0) errortime_count_o = $time;
            errors_count_o++;
        end
        if (!(compare_o_ref === (compare_o_ref ^ compare_o_dut ^ compare_o_ref))) begin
            if (errors_compare_o == 0) errortime_compare_o = $time;
            errors_compare_o++;
        end
        if (!(status_o_ref === (status_o_ref ^ status_o_dut ^ status_o_ref))) begin
            if (errors_status_o == 0) errortime_status_o = $time;
            errors_status_o++;
        end
        if (!(cause_o_ref === (cause_o_ref ^ cause_o_dut ^ cause_o_ref))) begin
            if (errors_cause_o == 0) errortime_cause_o = $time;
            errors_cause_o++;
        end
        if (!(epc_o_ref === (epc_o_ref ^ epc_o_dut ^ epc_o_ref))) begin
            if (errors_epc_o == 0) errortime_epc_o = $time;
            errors_epc_o++;
        end
        if (!(config_o_ref === (config_o_ref ^ config_o_dut ^ config_o_ref))) begin
            if (errors_config_o == 0) errortime_config_o = $time;
            errors_config_o++;
        end
        if (!(prid_o_ref === (prid_o_ref ^ prid_o_dut ^ prid_o_ref))) begin
            if (errors_prid_o == 0) errortime_prid_o = $time;
            errors_prid_o++;
        end
        if (!(timer_int_o_ref === (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref))) begin
            if (errors_timer_int_o == 0) errortime_timer_int_o = $time;
            errors_timer_int_o++;
        end
    end

    initial begin
        rst <= 1'b1; we_i <= 1'b0; waddr_i <= 5'd0; raddr_i <= 5'd0; data_i <= 32'h0; excepttype_i <= 32'h0;
        int_i <= 6'h0; current_inst_addr_i <= 32'h0; is_in_delayslot_i <= 1'b0;
        repeat (3) @(posedge clk);
        @(posedge clk) rst <= 1'b0;
        repeat (3) @(posedge clk);                       // raddr 0 right after reset
        for (int i = 0; i < 7; i++) @(posedge clk) raddr_i <= rdaddrs[i];
        // timer interrupt
        wr(5'd11, 32'd40);
        repeat (40) idle();
        wr(5'd11, 32'd120);                              // clears timer_int_o
        repeat (5) idle();
        wr(5'd9, 32'd100);
        repeat (30) idle();
        wr(5'd11, 32'd0);
        repeat (5) idle();
        // count wrap with compare set
        wr(5'd9, 32'hfffffff0);
        wr(5'd11, 32'd5);
        repeat (30) idle();
        // status / epc writes
        wr(5'd12, 32'h1000ff00);
        idle();
        wr(5'd14, 32'hbfc00100);
        idle();
        // exceptions
        exc(32'h8, 1'b0, 32'h00400010);
        idle();
        exc(32'ha, 1'b1, 32'h00400020);                  // EXL=1: epc/BD unchanged
        idle();
        exc(32'he, 1'b0, 32'h0);                         // ERET
        idle();
        exc(32'h1, 1'b1, 32'h00400030);
        exc(32'h1, 1'b0, 32'h00400040);                  // interrupt updates epc even with EXL=1
        exc(32'he, 1'b0, 32'h0);
        exc(32'hd, 1'b1, 32'h00400050);
        exc(32'he, 1'b0, 32'h0);
        exc(32'hc, 1'b0, 32'h00400060);
        exc(32'he, 1'b0, 32'h0);
        exc(32'h2, 1'b1, 32'h00400070);                  // unlisted types: no change
        exc(32'h5, 1'b1, 32'h00400080);
        exc(32'h100, 1'b1, 32'h00400090);
        idle();
        // random traffic
        repeat (3000) begin
            int r;
            r = $urandom % 100;
            if (r < 45) idle();
            else if (r < 52) wr(5'd12, ($urandom % 2) ? $urandom : (32'h10000000 | 32'($urandom % 2)));
            else if (r < 57) wr(5'd14, $urandom);
            else if (r < 61) wr(5'd9, ($urandom % 2) ? $urandom : compare_o_ref - 32'($urandom % 20));
            else if (r < 66) begin
                if (far_from_match()) wr(5'd11, ($urandom % 4 == 0) ? $urandom : count_o_ref + 32'd10 + 32'($urandom % 30));
                else idle();
            end
            else if (r < 82) begin
                int k;
                k = $urandom % 5;
                exc((k == 0) ? 32'h1 : (k == 1) ? 32'h8 : (k == 2) ? 32'ha : (k == 3) ? 32'hc : 32'hd, $urandom % 2, $urandom);
            end
            else if (r < 94) exc(32'he, $urandom % 2, $urandom);
            else exc(unlisted[$urandom % 8], $urandom % 2, $urandom);
        end
        repeat (3) @(posedge clk);
        #1 $finish;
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

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
