// Reference model: 5-state Moore FSM, two-stage description (state register + next-state/output logic).
// Asynchronous active-low reset to S0; flag = 1 only in S4 (function of the state only).
module RefModule (
    input      clk,
    input      rst,     // active low, asynchronous
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] cur, nxt;

    // stage 1: state register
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

    // Moore output
    always @(*) flag = (cur == S4);
endmodule
