module RefModule (
    input      clk,
    input      rst,      // active low, asynchronous
    input      data,
    output reg flag
);
    // Two-stage Moore FSM: state register + combinational next-state / output logic.
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, next_state;

    always @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else      state <= next_state;
    end

    always @(*) begin
        case (state)
            S0:      next_state = data ? S1 : S0;
            S1:      next_state = data ? S2 : S1;
            S2:      next_state = data ? S3 : S2;
            S3:      next_state = data ? S4 : S3;
            S4:      next_state = data ? S1 : S0;
            default: next_state = S0;
        endcase
    end

    // Moore output: flag = 1 in S4 only (and always 0 while rst is low)
    always @(*) begin
        flag = rst && (state == S4);
    end
endmodule
