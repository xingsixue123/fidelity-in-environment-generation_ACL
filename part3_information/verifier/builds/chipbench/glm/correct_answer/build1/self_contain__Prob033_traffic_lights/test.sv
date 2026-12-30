`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic pass_request;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [7:0] ref_clock;
    wire [7:0] cand_clock;
    wire  ref_red;
    wire  cand_red;
    wire  ref_yellow;
    wire  cand_yellow;
    wire  ref_green;
    wire  cand_green;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(ref_clock),
        .red(ref_red),
        .yellow(ref_yellow),
        .green(ref_green)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(cand_clock),
        .red(cand_red),
        .yellow(cand_yellow),
        .green(cand_green)
    );

    initial rst_n = 1'b0;
    initial pass_request = '0;

    task automatic randomize_inputs(input integer step);
        begin
            pass_request = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_clock !== cand_clock || ref_red !== cand_red || ref_yellow !== cand_yellow || ref_green !== cand_green) errors = errors + 1;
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
