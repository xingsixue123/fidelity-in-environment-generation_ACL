`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic mode;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [3:0] ref_number;
    wire [3:0] cand_number;
    wire  ref_zero;
    wire  cand_zero;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(ref_number),
        .zero(ref_zero)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(cand_number),
        .zero(cand_zero)
    );

    initial rst_n = 1'b0;
    initial mode = '0;

    task automatic randomize_inputs(input integer step);
        begin
            mode = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_number !== cand_number || ref_zero !== cand_zero) errors = errors + 1;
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
