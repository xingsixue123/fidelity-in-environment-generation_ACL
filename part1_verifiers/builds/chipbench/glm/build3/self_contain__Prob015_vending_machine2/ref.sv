module RefModule (
    input wire clk,
    input logic rst,
    input logic d1,
    input logic d2,
    input logic sel,
    output logic out1,
    output logic out2,
    output logic out3
);
    logic [1:0] amount;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin
            amount <= 0;
            out1 <= 0; out2 <= 0; out3 <= 0;
        end else begin
            if (d1) amount <= amount + 1;
            else if (d2) amount <= amount + 2;
            else amount <= amount;
            if (sel == 0) begin
                out1 <= (amount >= 3);
                out2 <= 0;
                out3 <= (amount == 4);
            end else begin
                out1 <= 0;
                out2 <= (amount >= 5);
                out3 <= (amount == 6);
            end
            if ((sel == 0 && amount >= 3) || (sel == 1 && amount >= 5)) amount <= 0;
        end
    end
endmodule

