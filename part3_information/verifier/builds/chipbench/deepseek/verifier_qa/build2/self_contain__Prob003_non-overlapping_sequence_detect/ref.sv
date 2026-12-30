module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4, S5 = 3'd5;
    localparam [2:0] SM = 3'd6, SN = 3'd7;
    reg [2:0] state;
    reg good;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S0;
            good <= 1'b1;
        end else begin
            case (state)
                S0: begin if (data != 1'b0) good <= 1'b0; state <= S1; end
                S1: begin if (data != 1'b1) good <= 1'b0; state <= S2; end
                S2: begin if (data != 1'b1) good <= 1'b0; state <= S3; end
                S3: begin if (data != 1'b1) good <= 1'b0; state <= S4; end
                S4: begin if (data != 1'b0) good <= 1'b0; state <= S5; end
                S5: begin
                    if (good && data == 1'b0) state <= SM;
                    else state <= SN;
                end
                SM: begin
                    state <= S1;
                    good <= (data == 1'b0);
                end
                SN: begin
                    state <= S1;
                    good <= (data == 1'b0);
                end
                default: begin
                    state <= S0;
                    good <= 1'b1;
                end
            endcase
        end
    end

    always @(*) begin
        match = rst_n && (state == SM);
        not_match = rst_n && (state == SN);
    end
endmodule
