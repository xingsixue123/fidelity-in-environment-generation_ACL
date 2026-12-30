`default_nettype wire
module RefModule (
    input      clk,
    input      rst,     // active low
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, S1011 = 3'd4;
    reg [2:0] state, nstate;
    always @(*) begin
        case (state)
            S0:    nstate = data ? S1    : S0;
            S1:    nstate = data ? S1    : S10;
            S10:   nstate = data ? S101  : S0;
            S101:  nstate = data ? S1011 : S10;
            S1011: nstate = data ? S1    : S10;
            default: nstate = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= nstate;
            flag  <= (state == S1011);
        end
    end
endmodule
