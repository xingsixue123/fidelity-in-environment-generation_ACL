module RefModule (
    input wire clk,
    input logic rst,
    output logic flag
);
    localparam S0=0,S1=1,S2=2,S3=3,S4=4;
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag <= 0;
        end else begin
            case (state)
                S0: state <= 1'b1 ? S1 : S0;
                S1: state <= 1'b1 ? S2 : S1;
                S2: state <= 1'b1 ? S3 : S2;
                S3: state <= 1'b1 ? S4 : S3;
                S4: state <= 1'b1 ? S1 : S0;
            endcase
            flag <= (state == S4);
        end
    end
endmodule

