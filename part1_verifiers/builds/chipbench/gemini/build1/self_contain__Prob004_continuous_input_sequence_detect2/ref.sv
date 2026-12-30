module RefModule (
    input  logic clk,
    input  logic rst_n,
    input  logic data,
    input  logic data_valid,
    output logic match
);
    localparam logic [2:0] S0 = 3'd0;
    localparam logic [2:0] S1 = 3'd1;
    localparam logic [2:0] S2 = 3'd2;
    localparam logic [2:0] S3 = 3'd3;
    localparam logic [2:0] S4 = 3'd4;

    logic [2:0] state, next_state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= S0;
        else
            state <= next_state;
    end

    always @(*) begin
        case (state)
            S0: next_state = data_valid ? (data ? S0 : S1) : S0;
            S1: next_state = data_valid ? (data ? S2 : S1) : S1;
            S2: next_state = data_valid ? (data ? S3 : S1) : S2;
            S3: next_state = data_valid ? (data ? S0 : S4) : S3;
            S4: next_state = data_valid ? (data ? S0 : S1) : S0;
            default: next_state = S0;
        endcase
    end

    assign match = (!rst_n) ? 1'b0 : (state == S4);
endmodule
