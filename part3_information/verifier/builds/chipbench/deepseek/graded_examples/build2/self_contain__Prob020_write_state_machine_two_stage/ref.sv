module RefModule (
    input  clk,
    input  rst,
    input  data,
    output reg flag
);
    parameter S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] current_state, next_state;
    always @(posedge clk or negedge rst) begin
        if (!rst) current_state <= S0;
        else current_state <= next_state;
    end
    always @(*) begin
        case (current_state)
            S0: begin next_state = data ? S1 : S0; flag = 1'b0; end
            S1: begin next_state = data ? S2 : S1; flag = 1'b0; end
            S2: begin next_state = data ? S3 : S2; flag = 1'b0; end
            S3: begin next_state = data ? S4 : S3; flag = 1'b0; end
            S4: begin next_state = data ? S1 : S0; flag = 1'b1; end
            default: begin next_state = S0; flag = 1'b0; end
        endcase
    end
endmodule
