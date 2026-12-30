`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic data;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_flag;
    wire  cand_flag;

    RefModule reference (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(ref_flag)
    );

    TopModule candidate (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(cand_flag)
    );

    initial rst = 1'b1;
    initial data = '0;

    task automatic randomize_inputs(input integer step);
        begin
            data = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_flag !== cand_flag) errors = errors + 1;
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
