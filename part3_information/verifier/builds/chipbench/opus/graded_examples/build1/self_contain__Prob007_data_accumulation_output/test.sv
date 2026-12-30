`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic [7:0] data_in,
    output logic       valid_a,
    output logic       ready_b
);
    task cyc(input bit va, input [7:0] d, input bit rb);
        @(posedge clk) begin valid_a <= va; data_in <= d; ready_b <= rb; end
    endtask

    // biased random data: extremes are common
    function automatic [7:0] rdata();
        case ($urandom % 6)
            0:       return 8'hFF;
            1:       return 8'h00;
            default: return $urandom;
        endcase
    endfunction

    // reset asserted at a clock edge, held over n rising edges, released at an edge
    task reset_cycles(input int n);
        @(posedge clk) begin rst_n <= 1'b0; valid_a <= $urandom; data_in <= $urandom; ready_b <= $urandom; end
        repeat (n - 1) @(posedge clk) begin valid_a <= $urandom; data_in <= $urandom; ready_b <= $urandom; end
        @(posedge clk) begin rst_n <= 1'b1; valid_a <= $urandom; data_in <= rdata(); ready_b <= $urandom; end
    endtask

    initial begin
        // power-up reset with traffic offered during reset
        rst_n <= 1'b0; valid_a <= 1'b1; data_in <= 8'd17; ready_b <= 1'b0;
        @(posedge clk) begin valid_a <= 1'b1; data_in <= 8'd33; ready_b <= 1'b1; end
        @(posedge clk) begin rst_n <= 1'b1; valid_a <= 1'b0; data_in <= 8'd0; ready_b <= 1'b1; end
        cyc(0, 0, 1);

        // full speed, both sides ready: one result every 4 cycles, no bubbles
        for (int i = 1; i <= 16; i++) cyc(1, i[7:0], 1);
        // maximum values (sum 1020 needs 10 bits)
        repeat (8) cyc(1, 8'hFF, 1);
        cyc(0, 8'h55, 1); cyc(0, 8'h55, 1);
        // downstream stalls while the result is valid: ready_a drops, inputs are held off
        cyc(1, 8'd10, 1); cyc(1, 8'd20, 1); cyc(1, 8'd30, 1); cyc(1, 8'd40, 0);
        repeat (4) cyc(1, 8'd99, 0);
        cyc(1, 8'd1, 1);                    // result taken and new group starts in the same cycle
        cyc(1, 8'd2, 0); cyc(1, 8'd3, 0); cyc(1, 8'd4, 0);
        repeat (3) cyc(1, 8'd200, 0);
        cyc(0, 8'd7, 1);                    // result taken with no new input: sum holds
        cyc(0, 8'd7, 0); cyc(0, 8'd7, 1);
        cyc(1, 8'd5, 0);                    // ready_b low but no valid result: still ready
        cyc(1, 8'd6, 0); cyc(1, 8'd7, 1); cyc(1, 8'd8, 1);
        cyc(1, 8'd9, 1);
        // upstream gaps inside a group
        cyc(1, 8'd100, 1); cyc(0, 8'd1, 1); cyc(1, 8'd101, 0); cyc(0, 8'd1, 0);
        cyc(0, 8'd1, 1); cyc(1, 8'd102, 1); cyc(1, 8'd103, 1); cyc(0, 8'd0, 0);
        cyc(0, 8'd0, 0); cyc(0, 8'd0, 1); cyc(0, 8'd0, 1);
        // ready_b toggling every cycle with full upstream traffic
        for (int i = 0; i < 24; i++) cyc(1, rdata(), i[0]);

        // reset in the middle of a group, and while a result is waiting
        cyc(1, 8'd50, 1); cyc(1, 8'd60, 1);
        reset_cycles(2);
        for (int i = 0; i < 6; i++) cyc(1, rdata(), 1);
        cyc(1, 8'd11, 1); cyc(1, 8'd12, 1); cyc(1, 8'd13, 1); cyc(1, 8'd14, 0);
        cyc(1, 8'd15, 0);
        reset_cycles(1);
        for (int i = 0; i < 8; i++) cyc(1, rdata(), 1);

        // random traffic with varying pressure on both sides
        for (int n = 0; n < 4000; n++) begin
            int pa, pb;
            pa = (n / 500) % 4;   // upstream valid probability class
            pb = (n / 250) % 4;   // downstream ready probability class
            if ($urandom % 700 == 0) reset_cycles(1 + $urandom % 2);
            else cyc(($urandom % 4) < pa + 1, rdata(), ($urandom % 4) < pb + 1);
        end
        repeat (6) cyc(0, 8'd0, 1);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_ready_a;
        int errortime_ready_a;
        int errors_valid_b;
        int errortime_valid_b;
        int errors_data_out;
        int errortime_data_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    logic       ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    logic [9:0] data_out_ref, data_out_dut;

    stimulus_gen stim1 (.clk, .rst_n, .data_in, .valid_a, .ready_b);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                           .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { ready_a_ref, valid_b_ref, data_out_ref } ===
                      ( { ready_a_ref, valid_b_ref, data_out_ref } ^ { ready_a_dut, valid_b_dut, data_out_dut } ^ { ready_a_ref, valid_b_ref, data_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin
            if (stats1.errors_ready_a == 0) stats1.errortime_ready_a = $time;
            stats1.errors_ready_a++;
        end
        if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin
            if (stats1.errors_valid_b == 0) stats1.errortime_valid_b = $time;
            stats1.errors_valid_b++;
        end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", stats1.errors_ready_a, stats1.errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (stats1.errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", stats1.errors_valid_b, stats1.errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (stats1.errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", stats1.errors_data_out, stats1.errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
