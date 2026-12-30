`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] data_in,
    output logic valid_a,
    output logic ready_b
);

    task automatic traffic(input int n, input int pa, input int pb);
        repeat (n) begin
            @(posedge clk);
            valid_a <= ($urandom % 100 < pa);
            ready_b <= ($urandom % 100 < pb);
            data_in <= ($urandom % 4 == 0) ? 8'hFF : $urandom;
        end
    endtask

    initial begin

        rst_n <= 1'b0; data_in <= 8'd0; valid_a <= 1'b0; ready_b <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        traffic(40, 100, 100);      // full speed, no bubbles
        traffic(60, 100, 50);
        traffic(60, 50, 100);
        traffic(100, 70, 30);
        traffic(60, 100, 0);        // downstream stalls
        traffic(30, 100, 100);
        traffic(200, 60, 60);
        traffic(5, 100, 0);
        #2 rst_n = 1'b0;            // reset between edges with valid_b pending
        traffic(3, 100, 100);
        #2 rst_n = 1'b1;
        traffic(50, 100, 100);
        traffic(150, 50, 50);
        traffic(2, 100, 100);
        #2 rst_n = 1'b0;            // reset mid-group
        traffic(2, 0, 0);
        #2 rst_n = 1'b1;
        traffic(100, 80, 80);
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

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    logic ready_a_ref;
    logic ready_a_dut;
    logic valid_b_ref;
    logic valid_b_dut;
    logic [9:0] data_out_ref;
    logic [9:0] data_out_dut;

    wire match_ready_a = (ready_a_ref === (ready_a_ref ^ ready_a_dut ^ ready_a_ref));
    wire match_valid_b = (valid_b_ref === (valid_b_ref ^ valid_b_dut ^ valid_b_ref));
    wire match_data_out = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));
    wire tb_match = match_ready_a & match_valid_b & match_data_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .data_in,
        .valid_a,
        .ready_b );

    RefModule good1 (
        .clk,
        .rst_n,
        .data_in,
        .valid_a,
        .ready_b,
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .data_in,
        .valid_a,
        .ready_b,
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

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
        if (!match_ready_a) begin
            if (stats1.errors_ready_a == 0) stats1.errortime_ready_a = $time;
            stats1.errors_ready_a = stats1.errors_ready_a + 1'b1;
        end
        if (!match_valid_b) begin
            if (stats1.errors_valid_b == 0) stats1.errortime_valid_b = $time;
            stats1.errors_valid_b = stats1.errors_valid_b + 1'b1;
        end
        if (!match_data_out) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out = stats1.errors_data_out + 1'b1;
        end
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

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
