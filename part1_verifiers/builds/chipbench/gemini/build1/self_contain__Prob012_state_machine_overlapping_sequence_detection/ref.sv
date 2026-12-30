module RefModule (
    input  logic clk,
    input  logic rst,
    input  logic data,
    output reg   flag
);
    localparam logic [2:0] S0 = 3'd0;
    localparam logic [2:0] S1 = 3'd1;
    localparam logic [2:0] S2 = 3'd2;
    localparam logic [2:0] S3 = 3'd3;
    localparam logic [2:0] S4 = 3'd4;

    logic [2:0] state, next_state;

    always @(posedge clk or negedge rst) begin
        if (!rst)
            state <= S0;
        else
            state <= next_state;
    end

    always @(*) begin
        case (state)
            S0: next_state = data ? S1 : S0;
            S1: next_state = data ? S1 : S2;
            S2: next_state = data ? S3 : S0;
            S3: next_state = data ? S4 : S2;
            S4: next_state = data ? S1 : S2;
            default: next_state = S0;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)
            flag <= 1'b0;
        else
            flag <= (state == S4);
    end
endmodule
