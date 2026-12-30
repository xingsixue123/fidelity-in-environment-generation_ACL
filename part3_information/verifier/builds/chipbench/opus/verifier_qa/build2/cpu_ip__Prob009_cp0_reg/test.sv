`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic we_i;
    logic [4:0] waddr_i;
    logic [4:0] raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0] int_i;
    logic [31:0] current_inst_addr_i;
    logic is_in_delayslot_i;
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

    bit last_cc = 1'b0;
    function automatic logic [4:0] rra();
        case ($urandom_range(0, 6))
            0: rra = 5'd9; 1: rra = 5'd11; 2: rra = 5'd12; 3: rra = 5'd13;
            4: rra = 5'd14; 5: rra = 5'd15; default: rra = 5'd16;
        endcase
    endfunction
    task automatic idle(input int n);
        repeat (n) @(posedge clk) begin
            we_i <= 0; excepttype_i <= 0; raddr_i <= rra();
            current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom;
        end
    endtask
    task automatic wr(input logic [4:0] a, input logic [31:0] d);
        @(posedge clk) begin
            we_i <= 1; waddr_i <= a; data_i <= d; excepttype_i <= 0;
            raddr_i <= (a == 5'd9 || (a >= 5'd11 && a <= 5'd16)) ? a : rra();
        end
        @(posedge clk) begin we_i <= 0; data_i <= $urandom; waddr_i <= $urandom; end
    endtask
    task automatic exc(input logic [31:0] t, input logic ds, input logic [31:0] pc);
        @(posedge clk) begin
            we_i <= 0; excepttype_i <= t; is_in_delayslot_i <= ds; current_inst_addr_i <= pc;
            raddr_i <= rra();
        end
        @(posedge clk) begin excepttype_i <= 0; current_inst_addr_i <= $urandom; is_in_delayslot_i <= $urandom; end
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

    int clocks = 0;
    int errors = 0;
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

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref)) begin
            if (errors_data_o == 0) errortime_data_o = $time;
            errors_data_o++;
            mm = 1;
        end
        if (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref)) begin
            if (errors_count_o == 0) errortime_count_o = $time;
            errors_count_o++;
            mm = 1;
        end
        if (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref)) begin
            if (errors_compare_o == 0) errortime_compare_o = $time;
            errors_compare_o++;
            mm = 1;
        end
        if (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref)) begin
            if (errors_status_o == 0) errortime_status_o = $time;
            errors_status_o++;
            mm = 1;
        end
        if (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref)) begin
            if (errors_cause_o == 0) errortime_cause_o = $time;
            errors_cause_o++;
            mm = 1;
        end
        if (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref)) begin
            if (errors_epc_o == 0) errortime_epc_o = $time;
            errors_epc_o++;
            mm = 1;
        end
        if (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref)) begin
            if (errors_config_o == 0) errortime_config_o = $time;
            errors_config_o++;
            mm = 1;
        end
        if (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref)) begin
            if (errors_prid_o == 0) errortime_prid_o = $time;
            errors_prid_o++;
            mm = 1;
        end
        if (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref)) begin
            if (errors_timer_int_o == 0) errortime_timer_int_o = $time;
            errors_timer_int_o++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (3) @(posedge clk);
        @(posedge clk) rst <= 0;
        repeat (2) @(posedge clk);             // raddr_i = 0 right after reset: data_o is 0
        // read every register
        for (int k = 0; k < 7; k++) @(posedge clk) raddr_i <= rra();
        for (int k = 0; k < 7; k++) @(posedge clk) begin
            case (k) 0: raddr_i <= 9; 1: raddr_i <= 11; 2: raddr_i <= 12; 3: raddr_i <= 13;
                     4: raddr_i <= 14; 5: raddr_i <= 15; default: raddr_i <= 16; endcase
        end
        // ---- timer: compare = count + 10, interrupt stays until compare is written
        wr(5'd11, count_o_ref + 32'd10);
        idle(20);
        wr(5'd11, count_o_ref + 32'd5);        // de-asserts, fires again later
        idle(12);
        wr(5'd9, compare_o_ref - 32'd4);       // count written close to compare
        idle(10);
        wr(5'd11, 32'd0);                      // compare 0: never fires, even when count wraps through 0
        wr(5'd9, 32'hFFFFFFF8);
        idle(16);
        wr(5'd11, 32'd3);                      // fires after the wrap
        idle(6);
        wr(5'd9, 32'd100);
        idle(3);
        // ---- STATUS / EPC writes
        wr(5'd12, 32'h1000FF01);
        wr(5'd12, 32'h10000000);
        wr(5'd14, 32'hBFC00100);
        wr(5'd12, 32'hFFFFFFFF);
        wr(5'd12, 32'h10000000);
        // ---- writes to registers that are not writable change nothing
        wr(5'd15, 32'h12345678);
        wr(5'd16, 32'h87654321);
        wr(5'd0,  32'hFFFFFFFF);
        wr(5'd10, 32'hFFFFFFFF);
        wr(5'd31, 32'hFFFFFFFF);
        idle(2);
        // ---- exceptions: EXL=0 then EXL=1, delay slot or not, ERET in between
        exc(32'h8, 0, 32'h00400100);
        exc(32'ha, 1, 32'h00400200);           // EXL=1: only ExcCode changes
        exc(32'h1, 1, 32'h00400300);           // interrupt: EPC/BD always updated
        exc(32'he, 0, 32'h00400400);           // ERET clears EXL
        exc(32'ha, 1, 32'h00400500);
        exc(32'he, 1, 32'h00400600);
        exc(32'hc, 0, 32'h00400700);
        exc(32'he, 0, 32'h0);
        exc(32'hd, 1, 32'h00400800);
        exc(32'h1, 0, 32'h00400900);
        exc(32'he, 0, 32'h0);
        exc(32'h1, 0, 32'h00400a00);
        exc(32'he, 0, 32'h0);
        // ---- other exception values change nothing
        exc(32'h2, 1, 32'h00400b00);
        exc(32'hf, 1, 32'h00400c00);
        exc(32'h10, 0, 32'h00400d00);
        exc(32'h108, 1, 32'h00400e00);
        exc(32'hb, 0, 32'h00400f00);
        exc(32'h8, 0, 32'h00401000);
        exc(32'h3, 1, 32'h00401100);
        exc(32'he, 0, 32'h0);
        idle(3);
        // ---- random traffic (no CAUSE writes, int_i = 0, no write together with an exception/ERET)
        repeat (2500) @(posedge clk) begin
            // last_cc: a COUNT/COMPARE write is applied at this edge (values read here do not include it yet)
            last_cc = we_i && (waddr_i == 5'd9 || waddr_i == 5'd11);
            raddr_i <= rra();
            current_inst_addr_i <= ($urandom_range(0, 1)) ? $urandom : $urandom_range(0, 7);
            is_in_delayslot_i <= $urandom;
            data_i <= $urandom;
            if ($urandom_range(0, 99) < 30) begin
                we_i <= 1; excepttype_i <= 0;
                case ($urandom_range(0, 9))
                    0, 1: begin waddr_i <= 5'd9;  data_i <= ($urandom_range(0, 1)) ? compare_o_ref - $urandom_range(0, 6) : $urandom; end
                    2, 3: if (!last_cc && (compare_o_ref == 32'd0 || (compare_o_ref - count_o_ref) > 32'd4)) begin
                              waddr_i <= 5'd11; data_i <= ($urandom_range(0, 3) == 0) ? 32'd0 : count_o_ref + $urandom_range(0, 12);
                          end else waddr_i <= 5'd12;
                    4, 5: waddr_i <= 5'd12;
                    6, 7: waddr_i <= 5'd14;
                    8:    waddr_i <= 5'd15 + $urandom_range(0, 1);
                    default: waddr_i <= $urandom_range(17, 31);
                endcase
            end else begin
                we_i <= 0; waddr_i <= $urandom;
                case ($urandom_range(0, 15))
                    0: excepttype_i <= 32'h1; 1: excepttype_i <= 32'h8; 2: excepttype_i <= 32'ha;
                    3: excepttype_i <= 32'hc; 4: excepttype_i <= 32'hd; 5, 6: excepttype_i <= 32'he;
                    7: excepttype_i <= $urandom_range(2, 7);
                    default: excepttype_i <= 32'h0;
                endcase
            end
        end
        @(posedge clk) begin we_i <= 0; excepttype_i <= 0; end
        @(posedge clk);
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
