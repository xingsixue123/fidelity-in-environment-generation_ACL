module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire data,
    output reg  flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] cur;

    // state register with asynchronous active-low reset; next state inline
    always @(posedge clk or negedge rst) begin
        if (!rst) cur <= S0;
        else begin
            case (cur)
                S0: cur <= data ? S1 : S0;
                S1: cur <= data ? S2 : S1;
                S2: cur <= data ? S3 : S2;
                S3: cur <= data ? S4 : S3;
                S4: cur <= data ? S1 : S0;
                default: cur <= S0;
            endcase
        end
    end

    // Moore output, 0 whenever rst is low
    always @(*) flag = rst && (cur == S4);
endmodule
