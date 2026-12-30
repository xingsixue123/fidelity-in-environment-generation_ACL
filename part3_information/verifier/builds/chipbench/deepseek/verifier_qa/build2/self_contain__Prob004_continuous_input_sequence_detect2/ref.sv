module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output reg  match
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, SM = 3'd4;
    reg [2:0] state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= S0;
        else if (!data_valid)
            state <= S0;
        else begin
            case (state)
                S0: state <= data ? S0 : S1;
                S1: state <= data ? S0 : S1;
                S2: state <= data ? S3 : S1;
                S3: state <= data ? S0 : SM;
                SM: state <= data ? S0 : S1;
                default: state <= S0;
            endcase
        end
    end

    always @(*) match = rst_n && (state == SM);
endmodule
