module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);

    localparam [3:0] S_IDLE      = 4'd0;
    localparam [3:0] S_M1        = 4'd1;
    localparam [3:0] S_M2        = 4'd2;
    localparam [3:0] S_M3        = 4'd3;
    localparam [3:0] S_M4        = 4'd4;
    localparam [3:0] S_M5        = 4'd5;
    localparam [3:0] S_MATCH     = 4'd6;
    localparam [3:0] S_F1        = 4'd7;
    localparam [3:0] S_F2        = 4'd8;
    localparam [3:0] S_F3        = 4'd9;
    localparam [3:0] S_F4        = 4'd10;
    localparam [3:0] S_F5        = 4'd11;
    localparam [3:0] S_NOT_MATCH = 4'd12;

    reg [3:0] state;
    reg [3:0] next_state;

    always @(*) begin
        case (state)
            S_IDLE,
            S_MATCH,
            S_NOT_MATCH: next_state = (data == 1'b0) ? S_M1 : S_F1;
            S_M1:        next_state = (data == 1'b1) ? S_M2 : S_F2;
            S_M2:        next_state = (data == 1'b1) ? S_M3 : S_F3;
            S_M3:        next_state = (data == 1'b1) ? S_M4 : S_F4;
            S_M4:        next_state = (data == 1'b0) ? S_M5 : S_F5;
            S_M5:        next_state = (data == 1'b0) ? S_MATCH : S_NOT_MATCH;
            S_F1:        next_state = S_F2;
            S_F2:        next_state = S_F3;
            S_F3:        next_state = S_F4;
            S_F4:        next_state = S_F5;
            S_F5:        next_state = S_NOT_MATCH;
            default:     next_state = S_IDLE;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= S_IDLE;
        else
            state <= next_state;
    end

    always @(*) begin
        if (!rst_n) begin
            match     = 1'b0;
            not_match = 1'b0;
        end else begin
            match     = (state == S_MATCH);
            not_match = (state == S_NOT_MATCH);
        end
    end

endmodule
