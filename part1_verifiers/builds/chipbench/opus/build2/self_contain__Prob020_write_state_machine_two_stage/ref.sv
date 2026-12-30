`timescale 1 ps/1 ps
// Reference: Moore FSM S0..S4 (table of the prompt), flag = (state == S4), async active-low rst.
module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    localparam logic [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, nstate;
    always @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else      state <= nstate;
    end
    always @* begin
        case (state)
            S0:      nstate = data ? S1 : S0;
            S1:      nstate = data ? S2 : S1;
            S2:      nstate = data ? S3 : S2;
            S3:      nstate = data ? S4 : S3;
            default: nstate = data ? S1 : S0;
        endcase
        flag = rst && (state == S4);
    end
endmodule
