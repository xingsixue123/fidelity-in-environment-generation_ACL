`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst,
    input data,
    output reg flag
);
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, SACC = 3'd4;
    reg [2:0] state;

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag <= 1'b0;
        end else begin
            flag <= (state == SACC);
            case (state)
                S0: state <= data ? S1 : S0;
                S1: state <= data ? S1 : S2;
                S2: state <= data ? S3 : S0;
                S3: state <= data ? SACC : S2;
                SACC: state <= data ? S1 : S2;
                default: state <= S0;
            endcase
        end
    end
endmodule
