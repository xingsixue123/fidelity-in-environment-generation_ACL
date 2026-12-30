module RefModule(
    input clk, rst, d1, d2, sel,
    output logic out1, out2, out3
);
    logic [3:0] amount;
    always_ff @(posedge clk or negedge rst) begin
        if(!rst) begin amount<=0; out1<=0; out2<=0; out3<=0; end
        else begin
            if (amount >= (sel ? 5 : 3)) begin
                out1 <= !sel; out2 <= sel; out3 <= (amount > (sel ? 5 : 3)); amount <= 0;
            end else begin
                out1<=0; out2<=0; out3<=0;
                amount <= amount + (d1 ? 1 : (d2 ? 2 : 0));
            end
        end
    end
endmodule
