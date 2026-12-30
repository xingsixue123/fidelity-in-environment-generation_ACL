`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input data,
    output reg match,
    output reg not_match
);
    reg [2:0] bitcnt;
    reg good;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bitcnt <= 3'd0;
            good <= 1'b0;
            match <= 1'b0;
            not_match <= 1'b0;
        end else begin
            match <= 1'b0;
            not_match <= 1'b0;
            if (bitcnt == 3'd5) begin
                if (good && data == 1'b0) match <= 1'b1;
                else not_match <= 1'b1;
                bitcnt <= 3'd0;
                good <= 1'b0;
            end else begin
                case (bitcnt)
                    3'd0: good <= (data == 1'b0);
                    3'd1: good <= good && (data == 1'b1);
                    3'd2: good <= good && (data == 1'b1);
                    3'd3: good <= good && (data == 1'b1);
                    3'd4: good <= good && (data == 1'b0);
                    default: good <= good && (data == 1'b0);
                endcase
                bitcnt <= bitcnt + 3'd1;
            end
        end
    end
endmodule
