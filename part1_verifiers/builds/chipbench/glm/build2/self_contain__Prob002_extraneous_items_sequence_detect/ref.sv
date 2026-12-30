module RefModule(
    input clk, rst_n, a, output logic match
);
    logic [8:0] shift;
    logic front, back;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin shift<=0; front<=0; back<=0; match<=0; end
        else begin shift<={shift[7:0],a}; front<=(shift[7:5]==3'b011); back<=(shift[2:0]==3'b110); match<=front&back; end
    end
endmodule
