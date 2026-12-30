module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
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
            S0:      next_state = data_valid ? (data ? S0 : S1) : S0;
            S1:      next_state = data_valid ? (data ? S2 : S1) : S1;
            S2:      next_state = data_valid ? (data ? S3 : S1) : S2;
            S3:      next_state = data_valid ? (data ? S0 : S4) : S3;
            S4:      next_state = data_valid ? (data ? S0 : S1) : S0;
            default: next_state = S0;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= S0;
        else
            state <= next_state;
    end

    assign match = rst_n ? (state == S4) : 1'b0;

endmodule
