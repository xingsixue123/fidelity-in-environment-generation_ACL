module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0,   // no useful suffix
                     S1 = 3'd1,   // "1"
                     S2 = 3'd2,   // "10"
                     S3 = 3'd3,   // "101"
                     S4 = 3'd4;   // "1011" seen (accept)
    reg [2:0] state, nxt;

    always @(*) begin
        case (state)
            S0:      nxt = data ? S1 : S0;
            S1:      nxt = data ? S1 : S2;
            S2:      nxt = data ? S3 : S0;
            S3:      nxt = data ? S4 : S2;
            S4:      nxt = data ? S1 : S2;     // overlap: only the last '1' is reused
            default: nxt = S0;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= nxt;
            flag  <= (state == S4);
        end
    end
endmodule
