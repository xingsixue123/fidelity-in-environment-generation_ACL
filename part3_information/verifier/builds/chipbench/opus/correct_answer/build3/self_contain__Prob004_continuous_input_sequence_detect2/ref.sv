// Reference model: Moore detector for 0110 over valid bits (invalid bits are ignored), non-overlapping:
// S0 none, S1 "0", S2 "01", S3 "011", S4 accept. match = 1 in S4 only (one cycle per detection);
// from S4 a valid bit restarts detection with that bit, an invalid cycle restarts from scratch.
// match is 0 whenever rst_n is low.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] st, nx;
    always @* begin
        nx = st;
        case (st)
            S0: if (data_valid) nx = data ? S0 : S1;
            S1: if (data_valid) nx = data ? S2 : S1;
            S2: if (data_valid) nx = data ? S3 : S1;
            S3: if (data_valid) nx = data ? S0 : S4;
            S4: nx = !data_valid ? S0 : (data ? S0 : S1);
            default: nx = S0;
        endcase
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= S0;
        else        st <= nx;
    end
    assign match = rst_n && (st == S4);
endmodule
