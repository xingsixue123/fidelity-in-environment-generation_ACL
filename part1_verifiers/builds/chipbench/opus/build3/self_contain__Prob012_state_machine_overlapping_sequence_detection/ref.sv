// Reference model: overlapping 1011 detector, Moore FSM; the edge completing 1011 enters the accept
// state, flag (registered) is 1 for one cycle after the following edge. rst is active low
// (sync vs async not specified; the testbench does not compare while rst is low).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, S1011 = 3'd4;
    reg [2:0] state, next;
    always @(*) begin
        case (state)
            S0:    next = data ? S1    : S0;
            S1:    next = data ? S1    : S10;
            S10:   next = data ? S101  : S0;
            S101:  next = data ? S1011 : S10;
            S1011: next = data ? S1    : S10;
            default: next = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0; flag <= 1'b0;
        end else begin
            state <= next;
            flag  <= (state == S1011);
        end
    end
endmodule
