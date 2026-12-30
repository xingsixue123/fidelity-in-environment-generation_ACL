module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state;

    always @(posedge clk or negedge rst) begin
        if (!rst)
            state <= S0;
        else begin
            case (state)
                S0: state <= data ? S1 : S0;
                S1: state <= data ? S2 : S1;
                S2: state <= data ? S3 : S2;
                S3: state <= data ? S4 : S3;
                S4: state <= data ? S1 : S0;
                default: state <= S0;
            endcase
        end
    end

    always @(*) flag = (state == S4);
endmodule
