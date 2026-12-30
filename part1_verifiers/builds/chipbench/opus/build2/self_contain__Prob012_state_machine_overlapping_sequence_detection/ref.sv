`timescale 1 ps/1 ps
// Reference: overlapping 1011 detector; Moore FSM, flag registered from (state == S4):
// the edge sampling the last 1 enters S4, the next edge sets flag for one cycle.
// rst: active-low reset (implemented asynchronous; the testbench accepts sync or async).
module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    localparam logic [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, nstate;
    always @* begin
        case (state)
            S0:      nstate = data ? S1 : S0;
            S1:      nstate = data ? S1 : S2;
            S2:      nstate = data ? S3 : S0;
            S3:      nstate = data ? S4 : S2;
            default: nstate = data ? S1 : S2;   // S4 (overlap: "1" or "10")
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= nstate;
            flag  <= (state == S4);
        end
    end
endmodule
