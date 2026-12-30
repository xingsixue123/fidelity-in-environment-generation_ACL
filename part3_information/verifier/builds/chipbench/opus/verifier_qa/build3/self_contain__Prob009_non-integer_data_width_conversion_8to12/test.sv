`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic valid_in,
    output logic [7:0] data_in
);

    task automatic traffic(input int n, input int pct);
        repeat (n) begin
            @(posedge clk);
            valid_in <= ($urandom % 100 < pct);
            data_in <= $urandom;
        end
    endtask

    initial begin

        rst_n <= 1'b0; valid_in <= 1'b1; data_in <= 8'hA5;   // inputs ignored during reset
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        traffic(30, 100);
        traffic(150, 50);
        traffic(150, 20);
        traffic(5, 100);
        #2 rst_n = 1'b0;           // reset after the 2nd input of a group
        traffic(3, 100);
        #2 rst_n = 1'b1;
        traffic(1, 100);
        traffic(4, 0);
        #2 rst_n = 1'b0;           // reset after the 1st input of a group
        traffic(2, 0);
        #2 rst_n = 1'b1;
        traffic(60, 100);
        traffic(200, 60);
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_valid_out;
        int errortime_valid_out;
        int errors_data_out;
        int errortime_data_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic valid_in;
    logic [7:0] data_in;
    logic valid_out_ref;
    logic valid_out_dut;
    logic [11:0] data_out_ref;
    logic [11:0] data_out_dut;

    wire match_valid_out = (valid_out_ref === (valid_out_ref ^ valid_out_dut ^ valid_out_ref));
    wire match_data_out = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));
    wire tb_match = match_valid_out & match_data_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .valid_in,
        .data_in );

    RefModule good1 (
        .clk,
        .rst_n,
        .valid_in,
        .data_in,
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .valid_in,
        .data_in,
        .valid_out(valid_out_dut),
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
        if (!match_valid_out) begin
            if (stats1.errors_valid_out == 0) stats1.errortime_valid_out = $time;
            stats1.errors_valid_out = stats1.errors_valid_out + 1'b1;
        end
        if (!match_data_out) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out = stats1.errors_data_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", stats1.errors_valid_out, stats1.errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
