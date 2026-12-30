module RefModule (
    input wire clk,
    input logic rst_n,
    input wire clk_fast,
    input wire clk_slow,
    input logic data_in,
    output logic data_out
);
    logic flag, flag_meta1, flag_meta2, flag_meta3;
    always_ff @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) flag <= 0;
        else if (data_in) flag <= ~flag;
    end
    always_ff @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            flag_meta1 <= 0;
            flag_meta2 <= 0;
            flag_meta3 <= 0;
            data_out <= 0;
        end else begin
            flag_meta1 <= flag;
            flag_meta2 <= flag_meta1;
            flag_meta3 <= flag_meta2;
            data_out <= (flag_meta2 != flag_meta3);
        end
    end
endmodule

