`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic a
);

    task automatic send(input logic [8:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) begin @(posedge clk); a <= v[i]; end
    endtask
    task automatic pat();
        send({3'b011, 3'($urandom), 3'b110}, 9);
    endtask

    initial begin

        rst_n <= 1'b0; a <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        send(9'b011_000_110, 9);
        send(9'b0, 4);
        send(9'b011_111_110, 9);
        send(9'b011_011_110, 9);
        send(9'b110_110_110, 9);
        send(9'b011_101_110, 9);
        send(9'b011_101_111, 9);
        send(9'b001_101_110, 9);
        send(9'b011_110_110, 9);
        send(9'b011_0, 4);                      // 011 011 0110 ... overlapping candidates
        send(9'b11_011_0110, 9);
        for (int k = 0; k < 8; k++) begin pat(); send(9'($urandom), $urandom % 4); end
        repeat (400) begin
            if ($urandom % 8 == 0) pat();
            else begin @(posedge clk); a <= $urandom; end
        end
        send(9'b011_010_110, 8);
        #2 rst_n = 1'b0;                        // reset mid-pattern
        send(9'b0, 2);
        #2 rst_n = 1'b1;
        send(9'b1_10, 3);
        send(9'b011_010_110, 9);
        repeat (100) begin
            if ($urandom % 6 == 0) pat();
            else begin @(posedge clk); a <= $urandom; end
        end
        repeat (4) @(posedge clk);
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
    logic a;
    logic match_ref;
    logic match_dut;

    wire match_match = (match_ref === (match_ref ^ match_dut ^ match_ref));
    wire tb_match = match_match;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .a );

    RefModule good1 (
        .clk,
        .rst_n,
        .a,
        .match(match_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .a,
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
