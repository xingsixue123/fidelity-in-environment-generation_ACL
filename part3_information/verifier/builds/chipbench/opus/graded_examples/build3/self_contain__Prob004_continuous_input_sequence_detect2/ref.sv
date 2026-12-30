`default_nettype wire

module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam logic [2:0] S0 = 3'd0,   // nothing
                           S1 = 3'd1,   // "0"
                           S2 = 3'd2,   // "01"
                           S3 = 3'd3,   // "011"
                           S4 = 3'd4;   // accept: "0110"

    reg [2:0] st, nx;

    always @(*) begin
        if (st == S4)            nx = (data_valid && !data) ? S1 : S0;  // no overlap; invalid -> restart
        else if (!data_valid)    nx = st;                              // invalid data is ignored
        else case (st)
            S0:      nx = data ? S0 : S1;
            S1:      nx = data ? S2 : S1;
            S2:      nx = data ? S3 : S1;
            S3:      nx = data ? S0 : S4;
            default: nx = S0;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= S0;
        else        st <= nx;
    end

    assign match = rst_n && (st == S4);   // Moore output, 0 while reset is active
endmodule
