`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic data;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_match;
    wire  cand_match;
    wire  ref_not_match;
    wire  cand_not_match;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(ref_match),
        .not_match(ref_not_match)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(cand_match),
        .not_match(cand_not_match)
    );

    initial rst_n = 1'b0;
    initial data = '0;

    task automatic randomize_inputs(input integer step);
        begin
            data = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_match !== cand_match || ref_not_match !== cand_not_match) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst_n = 1'b1;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
