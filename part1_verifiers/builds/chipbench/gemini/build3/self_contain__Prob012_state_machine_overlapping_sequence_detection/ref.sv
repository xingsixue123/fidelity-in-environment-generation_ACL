module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);

    localparam [2:0] S0 = 3'd0;
    localparam [2:0] S1 = 3'd1;
    localparam [2:0] S2 = 3'd2;
    localparam [2:0] S3 = 3'd3;
    localparam [2:0] S4 = 3'd4;

    reg [2:0] state;
    reg [2:0] next_state;

    always @(*) begin
        case (state)
            S0:      next_state = data ? S1 : S0;
            S1:      next_state = data ? S1 : S2;
            S2:      next_state = data ? S3 : S0;
            S3:      next_state = data ? S4 : S2;
            S4:      next_state = data ? S1 : S2;
            default: next_state = S0;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= next_state;
            flag  <= (state == S4);
        end
    end

endmodule
