module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] cur_state, nxt_state;

    // State register: asynchronous active-low reset
    always @(posedge clk or negedge rst) begin
        if (!rst) cur_state <= S0;
        else      cur_state <= nxt_state;
    end

    // Next-state and Moore output logic
    always @(*) begin
        case (cur_state)
            S0: nxt_state = data ? S1 : S0;
            S1: nxt_state = data ? S2 : S1;
            S2: nxt_state = data ? S3 : S2;
            S3: nxt_state = data ? S4 : S3;
            S4: nxt_state = data ? S1 : S0;
            default: nxt_state = S0;
        endcase
        flag = (cur_state == S4);
    end
endmodule
