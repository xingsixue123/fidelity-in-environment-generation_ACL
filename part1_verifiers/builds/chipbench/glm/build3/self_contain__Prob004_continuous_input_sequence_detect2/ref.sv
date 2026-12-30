module RefModule (
    input wire clk,
    input logic rst_n,
    input logic data_valid,
    output logic match
);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4;
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else if (!data_valid) state <= S0;
        else case (state)
            S0: state <= data_valid ? S0 : S1;
            S1: state <= data_valid ? S2 : S1;
            S2: state <= data_valid ? S2 : S3;
            S3: state <= data_valid ? S4 : S1;
            S4: state <= S0;
        endcase
    end
    assign match = (state == S4);
endmodule

