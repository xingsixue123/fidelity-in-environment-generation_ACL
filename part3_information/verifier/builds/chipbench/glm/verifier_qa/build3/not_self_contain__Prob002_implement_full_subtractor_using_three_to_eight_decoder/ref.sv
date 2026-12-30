module decoder_38(input E, A0, A1, A2, output reg Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n);
always @(*) begin
 {Y7n,Y6n,Y5n,Y4n,Y3n,Y2n,Y1n,Y0n} = 8'hff;
 if (E) case({A2,A1,A0})
  0:Y0n=0;1:Y1n=0;2:Y2n=0;3:Y3n=0;4:Y4n=0;5:Y5n=0;6:Y6n=0;7:Y7n=0;
 endcase
end
endmodule

module RefModule(input A, B, Ci, output D, Co);
 wire n0,n1,n2,n3,n4,n5,n6,n7;
 decoder_38 dec(.E(1'b1),.A0(B),.A1(A),.A2(Ci),.Y0n(n0),.Y1n(n1),.Y2n(n2),.Y3n(n3),.Y4n(n4),.Y5n(n5),.Y6n(n6),.Y7n(n7));
 assign D = ~n1 & ~n2 & ~n4 & ~n7;
 assign Co = ~n1 & ~n2 & ~n3 & ~n7;
endmodule
