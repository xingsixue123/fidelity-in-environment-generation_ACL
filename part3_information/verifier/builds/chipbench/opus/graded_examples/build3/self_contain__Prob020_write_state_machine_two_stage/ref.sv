`default_nettype wire

module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam logic [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;

    reg [2:0] current_state, next_state;

    // stage 1: state register, asynchronous active-low reset
    always @(posedge clk or negedge rst) begin
        if (!rst) current_state <= S0;
        else      current_state <= next_state;
    end

    // stage 2: next-state and Moore output logic
    always @(*) begin
        case (current_state)
            S0:      next_state = data ? S1 : S0;
            S1:      next_state = data ? S2 : S1;
            S2:      next_state = data ? S3 : S2;
            S3:      next_state = data ? S4 : S3;
            S4:      next_state = data ? S1 : S0;
            default: next_state = S0;
        endcase
        flag = (current_state == S4);
    end
endmodule
