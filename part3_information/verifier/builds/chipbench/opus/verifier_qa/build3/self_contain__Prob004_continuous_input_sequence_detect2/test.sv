`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic data,
    output logic data_valid
);

    // send bits MSB first, each with data_valid=1, optionally with invalid gaps
    task automatic send(input logic [15:0] v, input int n, input int gap_pct);
        for (int i = n - 1; i >= 0; i--) begin
            while ($urandom % 100 < gap_pct) begin
                @(posedge clk); data_valid <= 1'b0; data <= $urandom;
            end
            @(posedge clk); data_valid <= 1'b1; data <= v[i];
        end
    endtask
    task automatic gap(input int n);
        repeat (n) begin @(posedge clk); data_valid <= 1'b0; data <= $urandom; end
    endtask

    initial begin

        rst_n <= 1'b0; data <= 1'b0; data_valid <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        send(16'b0110, 4, 0); gap(3);
        send(16'b0110, 4, 40); gap(3);
        send(16'b0110_0110, 8, 0); gap(2);          // valid 0 in the match cycle starts the next one
        send(16'b0110_110, 7, 0); gap(2);           // valid 1 in the match cycle: back to start
        send(16'b0110, 4, 0); gap(1);               // invalid in the match cycle: back to start
        send(16'b110, 3, 0); gap(2);
        send(16'b0010110, 7, 0); gap(2);
        send(16'b0101_10, 6, 0); gap(2);
        send(16'b0111_0110, 8, 0); gap(2);
        send(16'b0110_0, 5, 0);
        send(16'b110, 3, 0); gap(2);
        send(16'b0110_0110_0110, 12, 0);
        send(16'b0110_0110_0110, 12, 30);
        repeat (600) begin
            if ($urandom % 5 == 0) send(16'b0110, 4, $urandom % 2 ? 0 : 30);
            else begin @(posedge clk); data_valid <= ($urandom % 4 != 0); data <= $urandom; end
        end
        send(16'b011, 3, 0);
        #2 rst_n = 1'b0;
        @(posedge clk); data_valid <= 1'b1; data <= 1'b0;
        @(posedge clk);
        #2 rst_n = 1'b1;
        send(16'b110, 3, 0); gap(2);
        send(16'b0110, 4, 0);
        repeat (100) begin @(posedge clk); data_valid <= $urandom; data <= $urandom; end
        repeat (3) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_match;
        int errortime_match;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic data;
    logic data_valid;
    logic match_ref;
    logic match_dut;

    wire match_match = (match_ref === (match_ref ^ match_dut ^ match_ref));
    wire tb_match = match_match;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .data,
        .data_valid );

    RefModule good1 (
        .clk,
        .rst_n,
        .data,
        .data_valid,
        .match(match_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .data,
        .data_valid,
        .match(match_dut) );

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
        if (!match_match) begin
            if (stats1.errors_match == 0) stats1.errortime_match = $time;
            stats1.errors_match = stats1.errors_match + 1'b1;
        end
    end

    final begin
        if (stats1.errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", stats1.errors_match, stats1.errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");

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
