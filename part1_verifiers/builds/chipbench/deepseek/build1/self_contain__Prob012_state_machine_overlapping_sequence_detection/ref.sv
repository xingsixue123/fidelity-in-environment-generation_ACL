module RefModule(
    input  clk,
    input  rst,
    input  data,
    output reg flag
);
    localparam [2:0] S0=3'd0,S1=3'd1,S2=3'd2,S3=3'd3,SA=3'd4;
    reg [2:0] state;
    reg [2:0] nstate;
    always @(*) begin
        case (state)
            S0: nstate = data ? S1 : S0;
            S1: nstate = data ? S1 : S2;
            S2: nstate = data ? S3 : S0;
            S3: nstate = data ? SA : S2;
            SA: nstate = data ? S1 : S2;
            default: nstate = S0;
        endcase
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            flag  <= (state == SA);
            state <= nstate;
        end
    end
endmodule
