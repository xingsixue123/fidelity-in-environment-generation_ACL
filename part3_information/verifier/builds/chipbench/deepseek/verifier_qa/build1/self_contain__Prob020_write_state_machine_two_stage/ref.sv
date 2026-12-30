module RefModule(
    input clk,
    input rst,
    input data,
    output reg flag
);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4;
    reg [2:0] state, next;
    always @(*) begin
        case (state)
            S0: next = data ? S1 : S0;
            S1: next = data ? S2 : S1;
            S2: next = data ? S3 : S2;
            S3: next = data ? S4 : S3;
            S4: next = data ? S1 : S0;
            default: next = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else state <= next;
    end
    always @(*) begin
        flag = (!rst) ? 1'b0 : (state == S4);
    end
endmodule
