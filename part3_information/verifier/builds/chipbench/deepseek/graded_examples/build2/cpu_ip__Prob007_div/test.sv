`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst,
    output logic signed_div_i,
    output logic [31:0] opdata1_i, opdata2_i,
    output logic start_i,
    output logic annul_i
);
    integer c;
    reg [31:0] a, b;
    initial begin
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        repeat (3) @(posedge clk);
        rst <= 0;
        for (c = 0; c < 24; c = c + 1) begin
            case (c)
                0: begin a = 32'd100; b = 32'd7;  signed_div_i <= 0; end
                1: begin a = 32'd255; b = 32'd1;  signed_div_i <= 0; end
                2: begin a = 32'd0;   b = 32'd5;  signed_div_i <= 0; end
                3: begin a = 32'd5;   b = 32'd0;  signed_div_i <= 0; end
                4: begin a = 32'hFFFFFFF9; b = 32'd3; signed_div_i <= 1; end
                5: begin a = 32'd7;   b = 32'hFFFFFFFD; signed_div_i <= 1; end
                6: begin a = 32'hFFFFFFF9; b = 32'hFFFFFFFD; signed_div_i <= 1; end
                default: begin
                    a = $urandom_range(0, 255);
                    b = $urandom_range(0, 255);
                    signed_div_i <= 0;
                end
            endcase
            opdata1_i <= a; opdata2_i <= b; start_i <= 1; annul_i <= 0;
            @(posedge clk);
            for (integer t = 0; t < 45; t = t + 1) begin
                @(posedge clk);
                if (c == 7 && t == 5) annul_i <= 1;
                else annul_i <= 0;
            end
            start_i <= 0;
            repeat (3) @(posedge clk);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst, signed_div_i, start_i, annul_i;
    logic [31:0] opdata1_i, opdata2_i;
    logic [63:0] res_r, res_d;
    logic ready_r, ready_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .signed_div_i(signed_div_i),
                      .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                      .start_i(start_i), .annul_i(annul_i));
    RefModule r(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                .result_o(res_r), .ready_o(ready_r));
    TopModule d(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                .result_o(res_d), .ready_o(ready_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({res_r, ready_r} !== {res_d, ready_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
