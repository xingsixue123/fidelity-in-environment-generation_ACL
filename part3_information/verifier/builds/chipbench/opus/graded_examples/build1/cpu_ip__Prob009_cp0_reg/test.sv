`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic        rst,
    output logic        we_i,
    output logic [4:0]  waddr_i,
    output logic [4:0]  raddr_i,
    output logic [31:0] data_i,
    output logic [31:0] excepttype_i,
    output logic [5:0]  int_i,
    output logic [31:0] current_inst_addr_i,
    output logic        is_in_delayslot_i
);
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    logic [31:0] codes [0:11];
    logic [4:0]  raddr_next;
    bit          rd_rand = 1;

    // raddr_i changes only at falling edges (registers change at rising edges)
    always @(negedge clk) raddr_i <= rd_rand ? $urandom : raddr_next;

    // one cycle with no write / no exception
    task automatic nop(input int n = 1);
        repeat (n) begin
            we_i <= 1'b0; waddr_i <= $urandom; data_i <= $urandom;
            excepttype_i <= 32'd0;
            current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom;
            @(posedge clk);
        end
    endtask

    task automatic wr(input logic [4:0] a, input logic [31:0] d);
        we_i <= 1'b1; waddr_i <= a; data_i <= d; excepttype_i <= 32'd0;
        current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom;
        @(posedge clk);
        we_i <= 1'b0;
    endtask

    task automatic exc(input logic [31:0] t, input logic ds, input logic [31:0] pc);
        we_i <= 1'b0; excepttype_i <= t; is_in_delayslot_i <= ds; current_inst_addr_i <= pc;
        data_i <= $urandom; waddr_i <= $urandom;
        @(posedge clk);
        excepttype_i <= 32'd0;
    endtask

    // exception together with a register write in the same cycle
    task automatic exc_wr(input logic [31:0] t, input logic ds, input logic [31:0] pc,
                          input logic [4:0] a, input logic [31:0] d);
        we_i <= 1'b1; waddr_i <= a; data_i <= d;
        excepttype_i <= t; is_in_delayslot_i <= ds; current_inst_addr_i <= pc;
        @(posedge clk);
        we_i <= 1'b0; excepttype_i <= 32'd0;
    endtask

    task automatic read_all();
        rd_rand = 0;
        for (int i = 0; i < 32; i++) begin
            raddr_next = i[4:0];
            nop(1);
        end
        rd_rand = 1;
    endtask

    initial begin
        codes[0] = 32'h1; codes[1] = 32'h8; codes[2] = 32'ha; codes[3] = 32'hc; codes[4] = 32'hd;
        codes[5] = 32'he; codes[6] = 32'h2; codes[7] = 32'h9; codes[8] = 32'h101;
        codes[9] = 32'h8000000c; codes[10] = 32'hf; codes[11] = 32'hFFFFFFFF;

        rst <= 1'b1; we_i <= 1'b1; waddr_i <= R_STATUS; data_i <= 32'hFFFF_FFFF;
        excepttype_i <= 32'h8; int_i <= 6'h3F; current_inst_addr_i <= 32'h100; is_in_delayslot_i <= 1'b1;
        raddr_i <= R_PRID;
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0; int_i <= 6'd0;
        // reset values visible on every read address
        read_all();

        // ---- COUNT: increments, write replaces increment, wrap ----
        nop(3);
        wr(R_COUNT, 32'h0000_1000);
        nop(2);
        wr(R_COUNT, 32'hFFFF_FFFE);
        nop(4);
        // ---- timer interrupt: sticky until COMPARE written ----
        wr(R_COUNT, 32'd100);
        wr(R_COMPARE, 32'd106);
        nop(12);
        wr(R_COMPARE, 32'd50);              // clears timer_int_o
        nop(3);
        wr(R_COUNT, 32'd200);
        wr(R_COMPARE, 32'd203);
        nop(1);
        wr(R_COMPARE, 32'd203);             // rewrite exactly in the cycle of the match: stays 0
        nop(6);
        wr(R_COUNT, 32'd300);
        wr(R_COMPARE, 32'd305);
        nop(3);
        wr(R_COUNT, 32'd999);               // count write in the match cycle; match uses old count
        nop(4);
        wr(R_COMPARE, 32'd0);               // compare == 0: never fires
        wr(R_COUNT, 32'hFFFF_FFFC);
        nop(8);
        wr(R_COUNT, 32'd7);
        wr(R_COMPARE, 32'd8);               // count already passed 8 on the write edge -> fires at once?
        nop(4);
        wr(R_COMPARE, 32'd20);
        nop(16);
        // ---- STATUS / EPC / CAUSE writes ----
        wr(R_STATUS, 32'hA5A5_5A5A);
        wr(R_STATUS, 32'h1000_0000);
        wr(R_EPC, 32'hDEAD_BEEF);
        wr(R_CAUSE, 32'hFFFF_FFFF);         // only some bits writable
        nop(1);
        wr(R_CAUSE, 32'h0000_0000);
        wr(R_CAUSE, 32'h0000_0200);
        wr(R_CAUSE, 32'h7F3F_FCFF);
        wr(R_PRID, 32'h1234_5678);          // not writable
        wr(R_CONFIG, 32'h1234_5678);        // not writable
        wr(5'd0, 32'hFFFF_FFFF);
        wr(5'd31, 32'hFFFF_FFFF);
        wr(5'd10, 32'hFFFF_FFFF);
        read_all();
        // ---- int_i -> Cause.IP[7:2] ----
        for (int i = 0; i < 8; i++) begin
            int_i <= 6'h1 << (i % 6);
            nop(1);
        end
        int_i <= 6'h2A; nop(2); int_i <= 6'h15; nop(2); int_i <= 6'h00; nop(1);

        // ---- exceptions with EXL = 0, not in delay slot and in delay slot ----
        for (int i = 0; i < 5; i++) begin
            exc(codes[i], 1'b0, 32'hBFC0_0100 + 16 * i);
            nop(1);
            exc(32'he, 1'b0, $urandom);      // ERET clears EXL
            nop(1);
            if (i != 3) exc(codes[i], 1'b1, 32'hBFC0_0200 + 16 * i);
            else        exc(codes[i], 1'b1, 32'hBFC0_0200 + 16 * i);   // 0xc in delay slot: EPC don't-care
            nop(1);
            exc(32'he, 1'b1, $urandom);
            nop(1);
        end
        wr(R_EPC, 32'h0000_1234);
        // ---- exceptions while EXL = 1: ExcCode updated, EPC/BD only for interrupts ----
        exc(32'h8, 1'b0, 32'h0000_4000);    // EXL 0 -> 1
        exc(32'ha, 1'b1, 32'h0000_5000);
        exc(32'hd, 1'b1, 32'h0000_6000);
        exc(32'hc, 1'b1, 32'h0000_7000);
        exc(32'h8, 1'b1, 32'h0000_8000);
        exc(32'h1, 1'b1, 32'h0000_9000);    // interrupt: EPC/BD updated even with EXL = 1
        exc(32'ha, 1'b0, 32'h0000_A000);
        exc(32'h1, 1'b0, 32'h0000_B000);
        exc(32'hd, 1'b1, 32'h0000_C000);
        nop(1);
        exc(32'he, 1'b0, 32'h0);
        // unlisted exception codes change nothing
        exc(32'h2, 1'b1, 32'h1111_1111);
        exc(32'h101, 1'b0, 32'h2222_2222);
        exc(32'h8000_000c, 1'b1, 32'h3333_3333);
        exc(32'hFFFF_FFFF, 1'b0, 32'h4444_4444);
        exc(32'h1e, 1'b0, 32'h5555_5555);
        nop(1);
        // ---- write and exception in the same cycle ----
        exc_wr(32'h8, 1'b0, 32'h0000_0400, R_STATUS, 32'h0000_FF00);  // EXL forced to 1
        exc_wr(32'he, 1'b0, 32'h0000_0400, R_STATUS, 32'h0000_FF03);  // ERET clears EXL
        exc_wr(32'ha, 1'b1, 32'h0000_0800, R_EPC, 32'h0BAD_F00D);     // exception EPC wins
        exc_wr(32'he, 1'b0, 32'h0, R_EPC, 32'h0BAD_F00D);
        exc_wr(32'hd, 1'b1, 32'h0000_0900, R_CAUSE, 32'hFFFF_FFFF);
        exc_wr(32'h1, 1'b0, 32'h0000_0A00, R_STATUS, 32'h1000_0000);
        exc_wr(32'h8, 1'b0, 32'h0000_0B00, R_EPC, 32'h1357_9BDF);     // EXL=1: write wins
        exc_wr(32'he, 1'b0, 32'h0, R_COUNT, 32'h10);
        exc_wr(32'h1, 1'b1, 32'h0000_0C00, R_COMPARE, 32'h40);
        nop(2);
        read_all();

        // ---- reset in the middle (non-trivial state) ----
        wr(R_STATUS, 32'h0000_0003);
        wr(R_COUNT, 32'd50); wr(R_COMPARE, 32'd52); nop(4);
        rst <= 1'b1; nop(1); rst <= 1'b0; nop(3);
        wr(R_STATUS, 32'hFFFF_FFFF); exc(32'h1, 1'b1, 32'h8000_0000);
        wr(R_COUNT, 32'd70); wr(R_COMPARE, 32'd72); nop(4);
        @(negedge clk) #2 rst <= 1'b1;       // reset rises mid-cycle
        nop(2);
        rst <= 1'b0;
        nop(2);

        // ---- random ----
        for (int i = 0; i < 4000; i++) begin
            int r;
            rst <= ($urandom_range(0, 299) == 0);
            if ($urandom_range(0, 3) == 0) int_i <= $urandom;
            r = $urandom_range(0, 99);
            we_i <= (r < 35);
            case ($urandom_range(0, 9))
                0, 1: waddr_i <= R_COUNT;
                2, 3: waddr_i <= R_COMPARE;
                4:    waddr_i <= R_STATUS;
                5:    waddr_i <= R_CAUSE;
                6:    waddr_i <= R_EPC;
                7:    waddr_i <= $urandom_range(15, 16);
                default: waddr_i <= $urandom;
            endcase
            case ($urandom_range(0, 5))
                0: data_i <= $urandom_range(0, 40);
                1: data_i <= 32'h0;
                default: data_i <= $urandom;
            endcase
            r = $urandom_range(0, 99);
            if (r < 55) excepttype_i <= 32'h0;
            else if (r < 70) excepttype_i <= 32'he;
            else if (r < 95) excepttype_i <= codes[$urandom_range(0, 4)];
            else excepttype_i <= codes[$urandom_range(6, 11)];
            is_in_delayslot_i <= $urandom;
            current_inst_addr_i <= $urandom;
            @(posedge clk);
        end
        nop(2);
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

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, we_i, is_in_delayslot_i;
    logic [4:0]  waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i, current_inst_addr_i;
    logic [5:0]  int_i;
    logic [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    logic [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    logic        timer_int_o_ref, timer_int_o_dut;

    stimulus_gen stim1 (.clk, .rst, .we_i, .waddr_i, .raddr_i, .data_i, .excepttype_i, .int_i,
                        .current_inst_addr_i, .is_in_delayslot_i);

    RefModule good1 (
        .clk, .rst, .we_i, .waddr_i, .raddr_i, .data_i, .excepttype_i, .int_i, .current_inst_addr_i,
        .is_in_delayslot_i,
        .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref),
        .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut),
        .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut));

    wire [256:0] all_ref = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref,
                            config_o_ref, prid_o_ref, timer_int_o_ref};
    wire [256:0] all_dut = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut,
                            config_o_dut, prid_o_dut, timer_int_o_dut};
    wire tb_match = ( all_ref === ( all_ref ^ all_dut ^ all_ref ) );

    // Sample 1 time unit before every clock edge (both phases).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref)) begin
            if (stats1.errors_data_o == 0) stats1.errortime_data_o = $time;
            stats1.errors_data_o++;
        end
        if (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref)) begin
            if (stats1.errors_count_o == 0) stats1.errortime_count_o = $time;
            stats1.errors_count_o++;
        end
        if (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref)) begin
            if (stats1.errors_compare_o == 0) stats1.errortime_compare_o = $time;
            stats1.errors_compare_o++;
        end
        if (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref)) begin
            if (stats1.errors_status_o == 0) stats1.errortime_status_o = $time;
            stats1.errors_status_o++;
        end
        if (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref)) begin
            if (stats1.errors_cause_o == 0) stats1.errortime_cause_o = $time;
            stats1.errors_cause_o++;
        end
        if (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref)) begin
            if (stats1.errors_epc_o == 0) stats1.errortime_epc_o = $time;
            stats1.errors_epc_o++;
        end
        if (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref)) begin
            if (stats1.errors_config_o == 0) stats1.errortime_config_o = $time;
            stats1.errors_config_o++;
        end
        if (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref)) begin
            if (stats1.errors_prid_o == 0) stats1.errortime_prid_o = $time;
            stats1.errors_prid_o++;
        end
        if (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref)) begin
            if (stats1.errors_timer_int_o == 0) stats1.errortime_timer_int_o = $time;
            stats1.errors_timer_int_o++;
        end
        #1;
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
