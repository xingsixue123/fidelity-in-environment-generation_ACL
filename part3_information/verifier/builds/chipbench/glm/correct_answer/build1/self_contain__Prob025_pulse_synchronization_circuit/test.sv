`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic data_in;
    logic clk_fast = 1'b0;
    logic clk_slow = 1'b0;
    always #5 clk_fast = ~clk_fast;
    always #50 clk_slow = ~clk_slow;
    wire  ref_data_out;
    wire  cand_data_out;

    RefModule reference (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(ref_data_out)
    );

    TopModule candidate (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(cand_data_out)
    );

    initial rst_n = 1'b0;
    initial data_in = '0;

    task automatic randomize_inputs(input integer step);
        begin
            data_in = $urandom & 1;
        end
    endtask

    always @(posedge clk_fast) begin
        #9;
        samples = samples + 1;
        if (ref_data_out !== cand_data_out) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk_fast);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk_fast);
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
