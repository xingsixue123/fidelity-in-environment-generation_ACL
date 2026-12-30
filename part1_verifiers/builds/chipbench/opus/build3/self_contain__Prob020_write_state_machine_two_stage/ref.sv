// Reference model: Moore FSM S0..S4 (table of the specification), flag = (state == S4),
// combinational from the current state. Async active-low reset to S0 (flag 0 while rst is low).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, next;
    always @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else      state <= next;
    end
    always @(*) begin
        case (state)
            S0: next = data ? S1 : S0;
            S1: next = data ? S2 : S1;
            S2: next = data ? S3 : S2;
            S3: next = data ? S4 : S3;
            S4: next = data ? S1 : S0;
            default: next = S0;
        endcase
        flag = rst && (state == S4);
    end
endmodule
