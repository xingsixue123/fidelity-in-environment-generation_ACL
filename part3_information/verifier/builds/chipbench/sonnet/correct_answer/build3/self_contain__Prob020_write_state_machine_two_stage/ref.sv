// Reference model: Moore FSM, two-stage description (state register + next-state logic),
// 5 states S0..S4, flag = (state == S4).  rst: active-low asynchronous reset to S0.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;

    reg [2:0] cur, nxt;

    // stage 1: state register (asynchronous active-low reset)
    always @(posedge clk or negedge rst) begin
        if (!rst) cur <= S0;
        else      cur <= nxt;
    end

    // stage 2: next-state logic
    always @(*) begin
        case (cur)
            S0:      nxt = data ? S1 : S0;
            S1:      nxt = data ? S2 : S1;
            S2:      nxt = data ? S3 : S2;
            S3:      nxt = data ? S4 : S3;
            S4:      nxt = data ? S1 : S0;
            default: nxt = S0;
        endcase
    end

    // Moore output: flag follows the registered state; it is 0 whenever rst is low
    always @(*) flag = rst && (cur == S4);
endmodule
