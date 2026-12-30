module RefModule (
    input wire clk,
    input logic rst_n,
    output logic match,
    output logic not_match
);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4,S5=5,S6=6,S7=7;
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else case (state)
            S0: state <= 1'b0 ? S1 : S7;
            S1: state <= 1'b1 ? S2 : S7;
            S2: state <= 1'b1 ? S3 : S7;
            S3: state <= 1'b1 ? S4 : S7;
            S4: state <= 1'b0 ? S5 : S7;
            S5: state <= S6;
            S6: state <= S0;
            S7: state <= 1'b0 ? S1 : S7;
        endcase
    end
    always_comb begin
        if (!rst_n) begin match=0; not_match=0; end
        else begin match=(state==S6); not_match=(state==S7); end
    end
endmodule

