`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic a,
    input wire match
);
    initial begin
        rst_n <= 0; a <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (300) @(posedge clk) a <= $urandom & 1;
        a <= 0; @(posedge clk); a <= 1; @(posedge clk); a <= 1; @(posedge clk); a <= 0;
        @(posedge clk); a <= 0; @(posedge clk); a <= 0; @(posedge clk); a <= 1; @(posedge clk); a <= 1; @(posedge clk); a <= 0;
        repeat (200) @(posedge clk) a <= $urandom & 1;
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic a;
     wire match_ref;
     wire match_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (match_ref === match_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut)
    );

    always @(posedge clk, negedge clk, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
