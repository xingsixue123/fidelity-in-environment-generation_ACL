`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [7:0] A
);
    initial begin

        A <= 8'd0;
        for (int i = 0; i < 256; i++) begin @(posedge clk); A <= i[7:0]; end
        repeat (100) begin @(posedge clk); A <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_B;
        int errortime_B;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [7:0] A;
    logic [15:0] B_ref;
    logic [15:0] B_dut;

    wire match_B = (B_ref === (B_ref ^ B_dut ^ B_ref));
    wire tb_match = match_B;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .A );

    RefModule good1 (
        .A,
        .B(B_ref) );

    TopModule top_module1 (
        .A,
        .B(B_dut) );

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
        if (!match_B) begin
            if (stats1.errors_B == 0) stats1.errortime_B = $time;
            stats1.errors_B = stats1.errors_B + 1'b1;
        end
    end

    final begin
        if (stats1.errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", stats1.errors_B, stats1.errortime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");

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
