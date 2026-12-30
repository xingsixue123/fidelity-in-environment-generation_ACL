`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic valid_in;
    logic [23:0] data_in;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_valid_out;
    wire  cand_valid_out;
    wire [127:0] ref_data_out;
    wire [127:0] cand_data_out;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(ref_valid_out),
        .data_out(ref_data_out)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(cand_valid_out),
        .data_out(cand_data_out)
    );

    initial rst_n = 1'b0;
    initial valid_in = '0;
    initial data_in = '0;

    task automatic randomize_inputs(input integer step);
        begin
            valid_in = $urandom & 1;
            data_in = $urandom % (2 ** (23 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_valid_out !== cand_valid_out || ref_data_out !== cand_data_out) errors = errors + 1;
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
