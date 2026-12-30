module RefModule(input clk, rst, d1, d2, sel,
    output reg out1, out2, out3);
    logic [2:0] amount, next_amount;
    always_comb begin
        next_amount = amount;
        if (!out1 && !out2) next_amount = d1 ? amount+1 : (d2 ? amount+2 : amount);
        if (sel==0 && next_amount>=3) begin out1=1; out3=(next_amount>3); out2=0; next_amount=0; end
        else if (sel==1 && next_amount>=5) begin out2=1; out3=(next_amount>5); out1=0; next_amount=0; end
        else begin out1=0; out2=0; out3=0; end
    end
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) amount <= 0;
        else amount <= next_amount;
    end
endmodule
