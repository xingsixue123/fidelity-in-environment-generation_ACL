`default_nettype wire

module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    // S0: no prefix, S1: "1", S2: "10", S3: "101", S4: "1011" (accept)
    localparam logic [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;

    reg [2:0] st, nx;

    always @(*) begin
        case (st)
            S0:      nx = data ? S1 : S0;
            S1:      nx = data ? S1 : S2;
            S2:      nx = data ? S3 : S0;
            S3:      nx = data ? S4 : S2;
            S4:      nx = data ? S1 : S2;   // overlapping: keep suffix "1" / "10"
            default: nx = S0;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st   <= S0;
            flag <= 1'b0;
        end else begin
            st   <= nx;
            flag <= (st == S4);   // registered: one cycle after the accept state is entered
        end
    end
endmodule
