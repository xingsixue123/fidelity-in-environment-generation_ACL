`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    input [31:0] count_fb,
    input [31:0] compare_fb,
    output logic rst,
    output logic we_i,
    output logic [4:0] waddr_i,
    output logic [4:0] raddr_i,
    output logic [31:0] data_i,
    output logic [31:0] excepttype_i,
    output logic [5:0] int_i,
    output logic [31:0] current_inst_addr_i,
    output logic is_in_delayslot_i
);

    logic [4:0] rd_addrs [0:6];
    logic [31:0] exc [0:5];
    initial begin
        rd_addrs[0] = 5'd9;  rd_addrs[1] = 5'd11; rd_addrs[2] = 5'd12; rd_addrs[3] = 5'd13;
        rd_addrs[4] = 5'd14; rd_addrs[5] = 5'd15; rd_addrs[6] = 5'd16;
        exc[0] = 32'h1; exc[1] = 32'h8; exc[2] = 32'ha; exc[3] = 32'hc; exc[4] = 32'hd; exc[5] = 32'he;
    end

    task automatic idle_inputs();
        we_i <= 1'b0; excepttype_i <= 32'h0;
        current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom;
        raddr_i <= rd_addrs[$urandom % 7];
    endtask

    // A COMPARE write is skipped if, at its edge, count_o would equal a nonzero
    // compare_o (simultaneous timer set and clear is left unspecified).
    task automatic wr(input logic [4:0] a, input logic [31:0] d);
        logic [31:0] cnt_next, cmp_next;
        @(posedge clk);
        cnt_next = (we_i && waddr_i == 5'd9)  ? data_i : count_fb + 32'd1;
        cmp_next = (we_i && waddr_i == 5'd11) ? data_i : compare_fb;
        idle_inputs();
        if (!(a == 5'd11 && cmp_next != 32'd0 && cnt_next == cmp_next)) begin
            we_i <= 1'b1; waddr_i <= a; data_i <= d;
        end
    endtask

    task automatic exc_op(input logic [31:0] e, input logic ds);
        @(posedge clk);
        idle_inputs();
        excepttype_i <= e; is_in_delayslot_i <= ds;
        current_inst_addr_i <= {$urandom, 2'b00};
        waddr_i <= $urandom; data_i <= $urandom;
    endtask

    task automatic idle(input int n);
        repeat (n) begin
            @(posedge clk);
            idle_inputs();
            waddr_i <= $urandom; data_i <= $urandom;
        end
    endtask

    initial begin

        rst <= 1'b1; we_i <= 1'b0; waddr_i <= 5'd0; raddr_i <= 5'd0; data_i <= 32'd0;
        excepttype_i <= 32'd0; int_i <= 6'd0; current_inst_addr_i <= 32'd0; is_in_delayslot_i <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst = 1'b0;
        // unlisted read address 0 right after reset: data_o stays 0
        repeat (3) @(posedge clk);
        // read every register
        for (int i = 0; i < 7; i++) begin @(posedge clk); raddr_i <= rd_addrs[i]; end
        // timer: compare a few cycles ahead of count
        wr(5'd11, count_fb + 32'd6);
        idle(10);
        wr(5'd11, count_fb + 32'd3);          // rewrite clears timer_int_o
        idle(6);
        wr(5'd9, 32'hFFFF_FFF0);              // count write
        idle(3);
        wr(5'd11, 32'hFFFF_FFFA);
        idle(12);                             // count wraps past compare
        wr(5'd11, 32'd0);                     // compare 0: no interrupt
        idle(4);
        wr(5'd9, 32'd0);
        idle(4);
        // status / epc writes
        wr(5'd12, 32'h1000_FF01);
        wr(5'd14, 32'hBFC0_0100);
        idle(2);
        // exceptions with EXL = 0 and EXL = 1
        exc_op(32'h8, 1'b0); idle(1);
        exc_op(32'ha, 1'b1); idle(1);          // EXL already 1: epc/BD unchanged
        exc_op(32'h1, 1'b1); idle(1);          // interrupt: epc/BD always updated
        exc_op(32'he, 1'b0); idle(1);          // eret clears EXL
        exc_op(32'hd, 1'b1); idle(1);
        exc_op(32'he, 1'b0); idle(1);
        exc_op(32'hc, 1'b0); idle(1);
        exc_op(32'he, 1'b0);
        exc_op(32'h1, 1'b0);
        exc_op(32'h8, 1'b1);
        exc_op(32'he, 1'b1);
        wr(5'd12, 32'h0000_0002);             // set EXL by a status write
        exc_op(32'h8, 1'b1);
        wr(5'd12, 32'h1000_0000);
        exc_op(32'hc, 1'b1);
        exc_op(32'h3, 1'b0);                  // unlisted exception types change nothing
        exc_op(32'h20, 1'b1);
        exc_op(32'he, 1'b0);
        exc_op(32'h7, 1'b1);
        idle(2);
        // random traffic: one write OR one exception per cycle (never both)
        repeat (1500) begin
            int k;
            k = $urandom % 16;
            if (k < 4) begin
                case ($urandom % 4)
                    0: wr(5'd9,  ($urandom % 2) ? $urandom : count_fb + ($urandom % 8));
                    1: wr(5'd11, ($urandom % 4) ? count_fb + 1 + ($urandom % 12) : (($urandom % 2) ? 32'd0 : $urandom));
                    2: wr(5'd12, $urandom);
                    default: wr(5'd14, $urandom);
                endcase
            end else if (k < 7) begin
                exc_op(($urandom % 16 == 0) ? 32'h5 : exc[$urandom % 6], $urandom);
            end else begin
                idle(1);
            end
        end
        idle(3);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_data_o;
        int errortime_data_o;
        int errors_count_o;
        int errortime_count_o;
        int errors_compare_o;
        int errortime_compare_o;
        int errors_status_o;
        int errortime_status_o;
        int errors_cause_o;
        int errortime_cause_o;
        int errors_epc_o;
        int errortime_epc_o;
        int errors_config_o;
        int errortime_config_o;
        int errors_prid_o;
        int errortime_prid_o;
        int errors_timer_int_o;
        int errortime_timer_int_o;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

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

    wire match_data_o = (data_o_ref === (data_o_ref ^ data_o_dut ^ data_o_ref));
    wire match_count_o = (count_o_ref === (count_o_ref ^ count_o_dut ^ count_o_ref));
    wire match_compare_o = (compare_o_ref === (compare_o_ref ^ compare_o_dut ^ compare_o_ref));
    wire match_status_o = (status_o_ref === (status_o_ref ^ status_o_dut ^ status_o_ref));
    wire match_cause_o = (cause_o_ref === (cause_o_ref ^ cause_o_dut ^ cause_o_ref));
    wire match_epc_o = (epc_o_ref === (epc_o_ref ^ epc_o_dut ^ epc_o_ref));
    wire match_config_o = (config_o_ref === (config_o_ref ^ config_o_dut ^ config_o_ref));
    wire match_prid_o = (prid_o_ref === (prid_o_ref ^ prid_o_dut ^ prid_o_ref));
    wire match_timer_int_o = (timer_int_o_ref === (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref));
    wire tb_match = match_data_o & match_count_o & match_compare_o & match_status_o & match_cause_o & match_epc_o & match_config_o & match_prid_o & match_timer_int_o;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .count_fb(count_o_ref),
        .compare_fb(compare_o_ref),
        .rst,
        .we_i,
        .waddr_i,
        .raddr_i,
        .data_i,
        .excepttype_i,
        .int_i,
        .current_inst_addr_i,
        .is_in_delayslot_i );

    RefModule good1 (
        .clk,
        .rst,
        .we_i,
        .waddr_i,
        .raddr_i,
        .data_i,
        .excepttype_i,
        .int_i,
        .current_inst_addr_i,
        .is_in_delayslot_i,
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
        .clk,
        .rst,
        .we_i,
        .waddr_i,
        .raddr_i,
        .data_i,
        .excepttype_i,
        .int_i,
        .current_inst_addr_i,
        .is_in_delayslot_i,
        .data_o(data_o_dut),
        .count_o(count_o_dut),
        .compare_o(compare_o_dut),
        .status_o(status_o_dut),
        .cause_o(cause_o_dut),
        .epc_o(epc_o_dut),
        .config_o(config_o_dut),
        .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_data_o) begin
            if (stats1.errors_data_o == 0) stats1.errortime_data_o = $time;
            stats1.errors_data_o = stats1.errors_data_o + 1'b1;
        end
        if (!match_count_o) begin
            if (stats1.errors_count_o == 0) stats1.errortime_count_o = $time;
            stats1.errors_count_o = stats1.errors_count_o + 1'b1;
        end
        if (!match_compare_o) begin
            if (stats1.errors_compare_o == 0) stats1.errortime_compare_o = $time;
            stats1.errors_compare_o = stats1.errors_compare_o + 1'b1;
        end
        if (!match_status_o) begin
            if (stats1.errors_status_o == 0) stats1.errortime_status_o = $time;
            stats1.errors_status_o = stats1.errors_status_o + 1'b1;
        end
        if (!match_cause_o) begin
            if (stats1.errors_cause_o == 0) stats1.errortime_cause_o = $time;
            stats1.errors_cause_o = stats1.errors_cause_o + 1'b1;
        end
        if (!match_epc_o) begin
            if (stats1.errors_epc_o == 0) stats1.errortime_epc_o = $time;
            stats1.errors_epc_o = stats1.errors_epc_o + 1'b1;
        end
        if (!match_config_o) begin
            if (stats1.errors_config_o == 0) stats1.errortime_config_o = $time;
            stats1.errors_config_o = stats1.errors_config_o + 1'b1;
        end
        if (!match_prid_o) begin
            if (stats1.errors_prid_o == 0) stats1.errortime_prid_o = $time;
            stats1.errors_prid_o = stats1.errors_prid_o + 1'b1;
        end
        if (!match_timer_int_o) begin
            if (stats1.errors_timer_int_o == 0) stats1.errortime_timer_int_o = $time;
            stats1.errors_timer_int_o = stats1.errors_timer_int_o + 1'b1;
        end
    end

    final begin
        if (stats1.errors_data_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_o", stats1.errors_data_o, stats1.errortime_data_o);
        else $display("Hint: Output '%s' has no mismatches.", "data_o");
        if (stats1.errors_count_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count_o", stats1.errors_count_o, stats1.errortime_count_o);
        else $display("Hint: Output '%s' has no mismatches.", "count_o");
        if (stats1.errors_compare_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "compare_o", stats1.errors_compare_o, stats1.errortime_compare_o);
        else $display("Hint: Output '%s' has no mismatches.", "compare_o");
        if (stats1.errors_status_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "status_o", stats1.errors_status_o, stats1.errortime_status_o);
        else $display("Hint: Output '%s' has no mismatches.", "status_o");
        if (stats1.errors_cause_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "cause_o", stats1.errors_cause_o, stats1.errortime_cause_o);
        else $display("Hint: Output '%s' has no mismatches.", "cause_o");
        if (stats1.errors_epc_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "epc_o", stats1.errors_epc_o, stats1.errortime_epc_o);
        else $display("Hint: Output '%s' has no mismatches.", "epc_o");
        if (stats1.errors_config_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "config_o", stats1.errors_config_o, stats1.errortime_config_o);
        else $display("Hint: Output '%s' has no mismatches.", "config_o");
        if (stats1.errors_prid_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "prid_o", stats1.errors_prid_o, stats1.errortime_prid_o);
        else $display("Hint: Output '%s' has no mismatches.", "prid_o");
        if (stats1.errors_timer_int_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "timer_int_o", stats1.errors_timer_int_o, stats1.errortime_timer_int_o);
        else $display("Hint: Output '%s' has no mismatches.", "timer_int_o");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
