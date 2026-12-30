`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic clk_in = 1'b0;
    always #5 clk_in = ~clk_in;
    wire  ref_clk_out7;
    wire  cand_clk_out7;

    RefModule reference (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(ref_clk_out7)
    );

    TopModule candidate (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(cand_clk_out7)
    );

    initial rst = 1'b1;

    task automatic randomize_inputs(input integer step);
        begin
        end
    endtask

    always @(posedge clk_in) begin
        #9;
        samples = samples + 1;
        if (ref_clk_out7 !== cand_clk_out7) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk_in);
        rst = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk_in);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst = 1'b1;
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
