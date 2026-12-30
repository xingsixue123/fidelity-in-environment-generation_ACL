`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic d1;
    logic d2;
    logic sel;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_out1;
    wire  cand_out1;
    wire  ref_out2;
    wire  cand_out2;
    wire  ref_out3;
    wire  cand_out3;

    RefModule reference (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(ref_out1),
        .out2(ref_out2),
        .out3(ref_out3)
    );

    TopModule candidate (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(cand_out1),
        .out2(cand_out2),
        .out3(cand_out3)
    );

    initial rst = 1'b1;
    initial d1 = '0;
    initial d2 = '0;
    initial sel = '0;

    task automatic randomize_inputs(input integer step);
        begin
            d1 = $urandom & 1;
            d2 = $urandom & 1;
            sel = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_out1 !== cand_out1 || ref_out2 !== cand_out2 || ref_out3 !== cand_out3) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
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
