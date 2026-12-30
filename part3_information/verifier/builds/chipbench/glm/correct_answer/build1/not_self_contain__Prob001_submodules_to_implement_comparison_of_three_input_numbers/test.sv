`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [7:0] ref_d;
    wire [7:0] cand_d;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(ref_d)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(cand_d)
    );

    initial rst_n = 1'b0;
    initial a = '0;
    initial b = '0;
    initial c = '0;

    task automatic randomize_inputs(input integer step);
        begin
            a = $urandom % (2 ** (7 + 1));
            b = $urandom % (2 ** (7 + 1));
            c = $urandom % (2 ** (7 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_d !== cand_d) errors = errors + 1;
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
