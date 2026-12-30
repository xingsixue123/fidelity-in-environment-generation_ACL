module RefModule(
    input clk,
    input rst,
    input data,
    output reg flag
);
    localparam S0=0,S1=1,S2=2,S3=3,ACC=4;
    reg [2:0] state, next;
    always @(*) begin
        case (state)
            S0: next = data ? S1 : S0;
            S1: next = data ? S1 : S2;
            S2: next = data ? S3 : S0;
            S3: next = data ? ACC : S2;
            ACC: next = data ? S1 : S2;
            default: next = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) begin state <= S0; flag <= 0; end
        else begin state <= next; flag <= (state == ACC); end
    end
endmodule
