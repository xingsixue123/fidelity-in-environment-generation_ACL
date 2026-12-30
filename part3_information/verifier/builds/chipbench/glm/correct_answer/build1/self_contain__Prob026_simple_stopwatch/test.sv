`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [5:0] ref_second;
    wire [5:0] cand_second;
    wire [5:0] ref_minute;
    wire [5:0] cand_minute;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .second(ref_second),
        .minute(ref_minute)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .second(cand_second),
        .minute(cand_minute)
    );

    initial rst_n = 1'b0;

    task automatic randomize_inputs(input integer step);
        begin
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_second !== cand_second || ref_minute !== cand_minute) errors = errors + 1;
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
