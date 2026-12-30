// Reference model: overlapping "1011" detector, Moore machine, registered flag.
//   state reached after an input bit = longest suffix of the stream that is a prefix of 1011
//   (S_ACC means the last four bits were 1011).
//   flag is registered from the accept state: it is high for the cycle after the edge that
//   follows the one that completed the sequence (two register stages from the last input bit).
module RefModule (
    input      clk,
    input      rst,        // active low
    input      data,
    output reg flag
);
    localparam [2:0] S_IDLE = 3'd0,   // no useful suffix
                     S_1    = 3'd1,   // "1"
                     S_10   = 3'd2,   // "10"
                     S_101  = 3'd3,   // "101"
                     S_ACC  = 3'd4;   // "1011"

    reg [2:0] state, next_state;

    always @(*) begin
        case (state)
            S_IDLE:  next_state = data ? S_1   : S_IDLE;
            S_1:     next_state = data ? S_1   : S_10;
            S_10:    next_state = data ? S_101 : S_IDLE;
            S_101:   next_state = data ? S_ACC : S_10;
            S_ACC:   next_state = data ? S_1   : S_10;     // overlap: the last '1' starts a new match
            default: next_state = S_IDLE;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S_IDLE;
            flag  <= 1'b0;
        end else begin
            state <= next_state;
            flag  <= (state == S_ACC);
        end
    end
endmodule
