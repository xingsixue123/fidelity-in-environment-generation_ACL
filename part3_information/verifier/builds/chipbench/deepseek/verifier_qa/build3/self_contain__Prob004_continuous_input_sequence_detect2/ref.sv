`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input data,
    input data_valid,
    output match
);
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, SACC = 3'd4;
    reg [2:0] state;

    assign match = (state == SACC);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S0;
        end else begin
            case (state)
                S0: if (data_valid) state <= data ? S0 : S1;
                S1: if (data_valid) state <= data ? S2 : S1;
                S2: if (data_valid) state <= data ? S3 : S1;
                S3: if (data_valid) state <= data ? S0 : SACC;
                SACC: begin
                    if (!data_valid) state <= S0;
                    else state <= data ? S0 : S1;
                end
                default: state <= S0;
            endcase
        end
    end
endmodule
