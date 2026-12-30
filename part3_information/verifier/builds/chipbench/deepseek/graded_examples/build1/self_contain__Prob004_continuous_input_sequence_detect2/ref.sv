module RefModule(
    input clk,
    input rst_n,
    input data,
    input data_valid,
    output match
);
    localparam S0=0, S1=1, S2=2, S3=3, ACC=4;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= S0;
        else if (st == ACC) begin
            if (!data_valid) st <= S0;
            else st <= data ? S0 : S1;
        end else if (data_valid) case (st)
            S0: st <= data ? S0 : S1;
            S1: st <= data ? S2 : S1;
            S2: st <= data ? S3 : S1;
            S3: st <= data ? S0 : ACC;
            default: st <= S0;
        endcase
    end
    assign match = rst_n && (st == ACC);
endmodule
