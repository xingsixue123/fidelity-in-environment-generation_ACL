// Reference: overlapping 1011 detector, Moore FSM; flag is registered from the state (high for one
// cycle starting at the edge after the FSM enters the accept state). Async active-low reset (rst).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam S0 = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, S1011 = 3'd4;
    reg [2:0] st, nx;
    always @(*) begin
        case (st)
            S0:      nx = data ? S1    : S0;
            S1:      nx = data ? S1    : S10;
            S10:     nx = data ? S101  : S0;
            S101:    nx = data ? S1011 : S10;
            S1011:   nx = data ? S1    : S10;
            default: nx = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) st <= S0;
        else      st <= nx;
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) flag <= 1'b0;
        else      flag <= (st == S1011);
    end
endmodule
