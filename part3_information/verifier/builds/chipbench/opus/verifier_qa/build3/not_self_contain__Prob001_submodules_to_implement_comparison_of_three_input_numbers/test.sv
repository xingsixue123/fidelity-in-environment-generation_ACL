`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] a,
    output logic [7:0] b,
    output logic [7:0] c
);

    task automatic rnd();
        case ($urandom % 4)
            0: begin a <= $urandom; b <= $urandom; c <= $urandom; end
            1: begin logic [7:0] v; v = $urandom; a <= v; b <= v; c <= ($urandom % 2) ? v : $urandom; end
            2: begin a <= $urandom % 4; b <= $urandom % 4; c <= $urandom % 4; end
            default: begin a <= 8'hFF - ($urandom % 3); b <= 8'hFF - ($urandom % 3); c <= ($urandom % 2) ? 8'h00 : 8'hFF; end
        endcase
    endtask

    initial begin

        rst_n <= 1'b0; a <= 8'd9; b <= 8'd5; c <= 8'd7;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (400) begin @(posedge clk); rnd(); end
        #2 rst_n = 1'b0;                       // asynchronous reset mid-run
        repeat (2) begin @(posedge clk); rnd(); end
        #2 rst_n = 1'b1;
        repeat (100) begin @(posedge clk); rnd(); end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_d;
        int errortime_d;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    logic [7:0] d_ref;
    logic [7:0] d_dut;

    wire match_d = (d_ref === (d_ref ^ d_dut ^ d_ref));
    wire tb_match = match_d;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .a,
        .b,
        .c );

    RefModule good1 (
        .clk,
        .rst_n,
        .a,
        .b,
        .c,
        .d(d_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .a,
        .b,
        .c,
        .d(d_dut) );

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
        if (!match_d) begin
            if (stats1.errors_d == 0) stats1.errortime_d = $time;
            stats1.errors_d = stats1.errors_d + 1'b1;
        end
    end

    final begin
        if (stats1.errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", stats1.errors_d, stats1.errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");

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
